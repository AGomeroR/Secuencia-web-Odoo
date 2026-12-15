#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Website Sequence Optimizer for Odoo (v2)
Optimizes product website_sequence ("Destacado" order in the shop).

Only products visible in the shop (active, sellable, published) are ranked.
They get sequences 10, 20, 30 ... up to the end of the visible block.
Before writing them, any hidden product (archived, unpublished or not
sellable) whose sequence falls inside that block is moved after the highest
sequence in the database, so no visible product ever shares its number with a
hidden one. Hidden products are moved in blocks of --batch-size that share one
number per block (they are never shown, so they don't need their own number).

Ranking of visible products (first criterion wins, the next ones break ties):
1. Available to buy: positive stock in any internal location of any company
   (including the Dropshipping warehouse), products that don't track inventory,
   or products that allow ordering when out of stock.
2. eCommerce readiness: number of criteria met (public category, image,
   website description).
3. Sales over the last N days from sale.report (confirmed orders).
   Metric selectable with --sales-metric:
     revenue (default): revenue first, then units
     units:             units first, then revenue
4. List price (higher first), so products with no sales history do not
   default to the cheapest items.

Writes happen once per product, only when the sequence changes, in ranking
order (best products are fixed first).

Speed: every XML-RPC call checks the API key, which Odoo makes deliberately
slow (~1 s). So the script sends few, large calls:
- Hidden products: one write() per block of --batch-size products.
- Visible products: a small server action ("Website Sequence Optimizer
  (script)") is created, run once per block of --batch-size products with the
  new sequences in its context, and deleted at the end. Use --no-server-action
  to fall back to one write() per product.

Usage:
    python website_sequence_optimizer.py --dry-run          # Preview only
    python website_sequence_optimizer.py                    # Apply
    python website_sequence_optimizer.py --verbose          # Show the top 20
    python website_sequence_optimizer.py --sales-metric units
    python website_sequence_optimizer.py --dry-run --preview-category 277
"""

import argparse
import json
import os
import sys
import threading
import time
import xmlrpc.client
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

from dotenv import load_dotenv

load_dotenv()

ODOO_URL = os.getenv('ODOO_URL')
ODOO_DATABASE = os.getenv('ODOO_DB')
ODOO_USERNAME = os.getenv('ODOO_USER')
ODOO_API_KEY = os.getenv('ODOO_API_KEY')

LOG_FILE = "website_sequence_optimization.log"
READ_BATCH = 2000          # ids/records per read call (no images are downloaded)
SEQUENCE_STEP = 10         # gaps let you insert a product by hand between two others
DEFAULT_SALES_DAYS = 365
DEFAULT_WORKERS = 2        # parallel calls (blocks with the server action, products without)
DEFAULT_BATCH = 1000       # products per write call / server action run
WRITE_RETRIES = 3
SERVER_ACTION_NAME = 'Website Sequence Optimizer (script)'
SERVER_ACTION_CODE = """data = env.context.get('website_sequence_map') or {}
records = env['product.template'].with_context(active_test=False).browse([int(k) for k in data])
records.mapped(lambda r: r.write({'website_sequence': data[str(r.id)]}))
action = {'written': len(records)}
"""
ALL_CONTEXT = {'active_test': False}   # include archived products in searches

# Products the shop can show
VISIBLE_DOMAIN = [('active', '=', True), ('sale_ok', '=', True), ('is_published', '=', True)]
HIDDEN_DOMAIN = ['|', '|', ('active', '=', False), ('sale_ok', '=', False), ('is_published', '=', False)]


class WebsiteSequenceOptimizer:
    def __init__(self, dry_run=False, verbose=False, workers=DEFAULT_WORKERS,
                 sales_days=DEFAULT_SALES_DAYS, sales_metric='revenue', preview_category=None,
                 batch_size=DEFAULT_BATCH, use_server_action=True):
        self.dry_run = dry_run
        self.batch_size = max(1, batch_size)
        self.use_server_action = use_server_action
        self.server_action_id = None
        self.verbose = verbose
        self.workers = max(1, workers)
        self.sales_days = sales_days
        self.sales_metric = sales_metric
        self.preview_category = preview_category
        self.uid = None
        self.optimization_log = []
        self._local = threading.local()
        self._log_lock = threading.Lock()

    # ------------------------------------------------------------------ utils
    def log(self, message, level="INFO"):
        entry = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {level}: {message}"
        with self._log_lock:
            print(entry)
            self.optimization_log.append(entry)
            try:
                with open(LOG_FILE, 'a', encoding='utf-8') as f:
                    f.write(entry + "\n")
            except Exception as e:
                print(f"Warning: Could not write to log file: {e}")

    @property
    def models(self):
        # ServerProxy is not thread-safe: one per thread
        if not hasattr(self._local, 'models'):
            self._local.models = xmlrpc.client.ServerProxy(
                f'{ODOO_URL}/xmlrpc/2/object', allow_none=True)
        return self._local.models

    def call(self, model, method, args, kwargs=None):
        return self.models.execute_kw(ODOO_DATABASE, self.uid, ODOO_API_KEY,
                                      model, method, args, kwargs or {})

    def search_ids(self, model, domain):
        return set(self.call(model, 'search', [domain], {'context': ALL_CONTEXT}))

    # ------------------------------------------------------------ connection
    def connect(self):
        self.log("🔗 Connecting to Odoo...")
        missing = [n for n, v in (('ODOO_URL', ODOO_URL), ('ODOO_DB', ODOO_DATABASE),
                                  ('ODOO_USER', ODOO_USERNAME), ('ODOO_API_KEY', ODOO_API_KEY)) if not v]
        if missing:
            raise Exception(f"Missing environment variables: {', '.join(missing)}")
        common = xmlrpc.client.ServerProxy(f'{ODOO_URL}/xmlrpc/2/common')
        self.uid = common.authenticate(ODOO_DATABASE, ODOO_USERNAME, ODOO_API_KEY, {})
        if not self.uid:
            raise Exception("Authentication failed. Check your API key and credentials.")
        self.log(f"✅ Connected as user ID {self.uid} "
                 f"(server {common.version().get('server_version', '?')})")
        if not self.call('product.template', 'check_access_rights', ['write'],
                         {'raise_exception': False}):
            raise Exception("User does not have write permissions on product.template")
        self.log("✅ Write permissions verified")

    # ------------------------------------------------------------- fetching
    def fetch_visible_products(self):
        """Products visible in the shop. Light fields only: images and
        descriptions are checked with search domains instead of downloading
        them (v1 downloaded every image_1920)."""
        ids = sorted(self.search_ids('product.template', VISIBLE_DOMAIN))
        self.log(f"📋 {len(ids)} products are visible in the shop (active, sellable, published)")
        fields = ['name', 'website_sequence', 'is_storable',
                  'allow_out_of_stock_order', 'list_price', 'public_categ_ids']
        products = []
        for i in range(0, len(ids), READ_BATCH):
            products.extend(self.call('product.template', 'read', [ids[i:i + READ_BATCH]],
                                      {'fields': fields, 'context': ALL_CONTEXT}))
        return products

    def fetch_readiness_sets(self):
        has_categ = self.search_ids('product.template', VISIBLE_DOMAIN + [('public_categ_ids', '!=', False)])
        has_image = self.search_ids('product.template', VISIBLE_DOMAIN + [('image_1920', '!=', False)])
        # Odoo 17+ may use description_ecommerce; older themes use website_description
        fields = self.call('product.template', 'fields_get', [], {'attributes': ['type']})
        desc_fields = [f for f in ('website_description', 'description_ecommerce') if f in fields]
        has_desc = set()
        for f in desc_fields:
            has_desc |= self.search_ids('product.template', VISIBLE_DOMAIN + [(f, '!=', False)])
        self.log(f"📊 Readiness: {len(has_categ)} with category, {len(has_image)} with image, "
                 f"{len(has_desc)} with description ({', '.join(desc_fields)})")
        return has_categ, has_image, has_desc

    def fetch_stocked_template_ids(self):
        """Positive quantity in any internal location, all companies."""
        company_ids = self.call('res.users', 'read', [[self.uid]],
                                {'fields': ['company_ids']})[0]['company_ids']
        context = {'allowed_company_ids': company_ids}
        domain = [('location_id.usage', '=', 'internal'), ('quantity', '>', 0)]
        stocked, offset = set(), 0
        while True:
            quants = self.call('stock.quant', 'search_read', [domain],
                               {'fields': ['product_tmpl_id'], 'limit': READ_BATCH,
                                'offset': offset, 'order': 'id', 'context': context})
            stocked.update(q['product_tmpl_id'][0] for q in quants if q.get('product_tmpl_id'))
            if len(quants) < READ_BATCH:
                break
            offset += READ_BATCH
        self.log(f"📦 {len(stocked)} products have stock ({len(company_ids)} companies)")
        return stocked

    def fetch_sales(self):
        """Revenue and units per template over the last N days, confirmed orders only.
        Returns None if sale.report cannot be grouped (falls back to sales_count)."""
        since = (datetime.now() - timedelta(days=self.sales_days)).strftime('%Y-%m-%d')
        domain = [('state', '=', 'sale'), ('date', '>=', since)]
        try:
            groups = self.call('sale.report', 'read_group',
                               [domain, ['price_subtotal:sum', 'product_uom_qty:sum'], ['product_tmpl_id']],
                               {'lazy': False})
        except xmlrpc.client.Fault as e:
            self.log(f"⚠️ sale.report read_group failed ({e.faultString[:120]}); "
                     f"falling back to sales_count", "WARNING")
            return None
        sales = {}
        for g in groups:
            if g.get('product_tmpl_id'):
                sales[g['product_tmpl_id'][0]] = (g.get('price_subtotal') or 0.0,
                                                  g.get('product_uom_qty') or 0.0)
        self.log(f"💶 Sales data for {len(sales)} products (last {self.sales_days} days, "
                 f"ranking by {self.sales_metric})")
        return sales

    # -------------------------------------------------------------- ranking
    def rank(self, products, stocked, has_categ, has_image, has_desc, sales):
        if sales is None:  # fallback: units from sales_count
            sales = {}
            ids = [p['id'] for p in products]
            for i in range(0, len(ids), READ_BATCH):
                for c in self.call('product.template', 'read', [ids[i:i + READ_BATCH]],
                                   {'fields': ['sales_count'], 'context': ALL_CONTEXT}):
                    sales[c['id']] = (0.0, c.get('sales_count') or 0.0)

        rows = []
        for p in products:
            pid = p['id']
            available = (not p.get('is_storable')) or p.get('allow_out_of_stock_order') or pid in stocked
            readiness = (pid in has_categ) + (pid in has_image) + (pid in has_desc)
            revenue, units = sales.get(pid, (0.0, 0.0))
            rows.append({
                'id': pid, 'name': p['name'],
                'current_sequence': p.get('website_sequence') or 0,
                'available': bool(available), 'criteria_met': readiness,
                'revenue': round(revenue, 2), 'units': units,
                'list_price': p.get('list_price') or 0.0,
                'public_categ_ids': p.get('public_categ_ids') or [],
            })

        if self.sales_metric == 'units':
            sales_key = lambda r: (r['units'], r['revenue'])
        else:
            sales_key = lambda r: (r['revenue'], r['units'])
        rows.sort(key=lambda r: (r['available'], r['criteria_met'],
                                 *sales_key(r), r['list_price'], -r['id']), reverse=True)
        for i, r in enumerate(rows, 1):
            r['new_sequence'] = i * SEQUENCE_STEP
            r['is_change'] = r['new_sequence'] != r['current_sequence']

        self.log(f"🎯 Ranked {len(rows)} products: {sum(r['available'] for r in rows)} available, "
                 f"{sum(r['is_change'] for r in rows)} need a new sequence")
        for n in (3, 2, 1, 0):
            self.log(f"   - {sum(r['criteria_met'] == n for r in rows)} with {n}/3 eCommerce criteria")
        self._preview(rows)
        return rows

    def _preview(self, rows):
        if not (self.verbose or self.preview_category):
            return
        subset, title = rows, "whole shop"
        if self.preview_category:
            subset = [r for r in rows if self.preview_category in r['public_categ_ids']]
            title = f"category {self.preview_category}"
        self.log(f"📋 Top 20 in {title}:")
        for r in subset[:20]:
            flag = "" if r['available'] else " [sin stock]"
            self.log(f"   {r['new_sequence']:>7} {r['name'][:60]}{flag} | "
                     f"{r['revenue']:.0f} € / {r['units']:.0f} uds | {r['criteria_met']}/3")

    # ------------------------------------------------- hidden product clashes
    def plan_hidden_moves(self, rows):
        """Hidden products (archived, unpublished or not sellable) whose sequence
        falls inside the visible block [0, last visible sequence] are moved after
        the highest sequence in the database, keeping their relative order."""
        if not rows:
            return []
        block_end = rows[-1]['new_sequence']
        clash_ids = sorted(self.search_ids('product.template', HIDDEN_DOMAIN + [
            ('website_sequence', '<=', block_end)]))
        if not clash_ids:
            self.log(f"✅ No hidden product uses a sequence between 0 and {block_end}")
            return []
        hidden = []
        for i in range(0, len(clash_ids), READ_BATCH):
            hidden.extend(self.call('product.template', 'read', [clash_ids[i:i + READ_BATCH]],
                                    {'fields': ['name', 'website_sequence'], 'context': ALL_CONTEXT}))
        hidden.sort(key=lambda p: (p.get('website_sequence') or 0, p['id']))
        top = self.call('product.template', 'search_read', [[]],
                        {'fields': ['website_sequence'], 'order': 'website_sequence desc',
                         'limit': 1, 'context': ALL_CONTEXT})
        base = max(block_end, (top[0]['website_sequence'] or 0) if top else 0)
        moves = []
        for i, p in enumerate(hidden):
            # one shared number per block keeps the rough order and allows one write() per block
            moves.append({'id': p['id'], 'name': p['name'],
                          'current_sequence': p.get('website_sequence') or 0,
                          'new_sequence': base + (i // self.batch_size + 1) * SEQUENCE_STEP,
                          'is_change': True})
        self.log(f"🙈 {len(moves)} hidden products use sequences inside the visible block "
                 f"(0–{block_end}); they will be moved to {moves[0]['new_sequence']}–{moves[-1]['new_sequence']} first")
        return moves

    # -------------------------------------------------------------- writing
    def _retry(self, label, fn):
        for attempt in range(1, WRITE_RETRIES + 1):
            try:
                fn()
                return True
            except (xmlrpc.client.ProtocolError, ConnectionError, OSError) as e:
                if attempt == WRITE_RETRIES:
                    self.log(f"   ❌ {label}: {e}", "ERROR")
                    return False
                time.sleep(2 * attempt)
            except xmlrpc.client.Fault as e:
                self.log(f"   ❌ {label}: {e.faultString[:200]}", "ERROR")
                return False

    def _chunks(self, rows):
        return [rows[i:i + self.batch_size] for i in range(0, len(rows), self.batch_size)]

    def _run_parallel(self, jobs, label):
        """jobs: list of (count, callable). Logs progress in products."""
        total = sum(n for n, _ in jobs)
        done = ok = failed = 0
        start = time.time()
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(fn): n for n, fn in jobs}
            for fut in as_completed(futures):
                n = futures[fut]
                done += n
                if fut.result():
                    ok += n
                else:
                    failed += n
                rate = done / max(1e-6, time.time() - start)
                self.log(f"   … {label}: {done}/{total} ({rate:.0f}/s, "
                         f"~{(total - done) / max(rate, 0.1) / 60:.1f} min left)")
        self.log(f"📊 {label}: {ok} successful, {failed} failed")
        return failed == 0

    def write_hidden(self, moves):
        """Hidden moves share one value per block: one write() per block."""
        by_value = {}
        for m in moves:
            by_value.setdefault(m['new_sequence'], []).append(m['id'])
        jobs = []
        for value, ids in sorted(by_value.items()):
            jobs.append((len(ids), lambda ids=ids, value=value: self._retry(
                f"block → {value}", lambda: self.call('product.template', 'write',
                                                      [ids, {'website_sequence': value}],
                                                      {'context': ALL_CONTEXT}))))
        return self._run_parallel(jobs, "hidden")

    def _ensure_server_action(self):
        model_id = self.call('ir.model', 'search', [[('model', '=', 'product.template')]])[0]
        vals = {'name': SERVER_ACTION_NAME, 'model_id': model_id, 'state': 'code',
                'code': SERVER_ACTION_CODE}
        existing = self.call('ir.actions.server', 'search', [[('name', '=', SERVER_ACTION_NAME)]])
        if existing:
            self.call('ir.actions.server', 'write', [existing[:1], vals])
            self.server_action_id = existing[0]
        else:
            self.server_action_id = self.call('ir.actions.server', 'create', [vals])

    def _remove_server_action(self):
        if self.server_action_id:
            try:
                self.call('ir.actions.server', 'unlink', [[self.server_action_id]])
            except Exception as e:
                self.log(f"⚠️ Could not delete server action '{SERVER_ACTION_NAME}': {e}", "WARNING")
            self.server_action_id = None

    def write_visible(self, todo):
        if self.use_server_action:
            try:
                self._ensure_server_action()
            except xmlrpc.client.Fault as e:
                self.log(f"⚠️ Could not create the server action ({e.faultString[:120]}); "
                         f"falling back to one write per product", "WARNING")
        if self.server_action_id:
            jobs = []
            for chunk in self._chunks(todo):
                seq_map = {str(r['id']): r['new_sequence'] for r in chunk}
                jobs.append((len(chunk), lambda seq_map=seq_map, first=chunk[0]['new_sequence']: self._retry(
                    f"block from {first}", lambda: self.call(
                        'ir.actions.server', 'run', [[self.server_action_id]],
                        {'context': {'website_sequence_map': seq_map}}))))
            try:
                return self._run_parallel(jobs, "visible")
            finally:
                self._remove_server_action()
        jobs = [(1, lambda r=r: self._write_one(r)) for r in todo]
        return self._run_parallel(jobs, "visible")

    def _write_one(self, row):
        return self._retry(row['name'][:50], lambda: self.call(
            'product.template', 'write', [[row['id']], {'website_sequence': row['new_sequence']}],
            {'context': ALL_CONTEXT}))

    def apply_updates(self, rows, hidden_moves):
        todo = [r for r in rows if r['is_change']]  # already in ranking order
        if not todo and not hidden_moves:
            self.log("ℹ️ No updates needed")
            return True
        if self.dry_run:
            self.log(f"🔍 DRY RUN: would move {len(hidden_moves)} hidden products, "
                     f"then update {len(todo)} visible products")
            return True

        # 1) Free the visible block first: hidden products out of the way
        if hidden_moves:
            self.log(f"🔄 Moving {len(hidden_moves)} hidden products out of the visible block...")
            if not self.write_hidden(hidden_moves):
                self.log("❌ Some hidden products could not be moved; visible products were "
                         "NOT written to avoid shared sequences. Fix the errors and run again.", "ERROR")
                return False
        if not todo:
            return True
        # 2) Visible products, best first
        self.log(f"🔄 Writing {len(todo)} visible products (best first, blocks of {self.batch_size}, "
                 f"{self.workers} in parallel)...")
        return self.write_visible(todo)

    def save_report(self, rows, hidden_moves):
        report_file = f"website_sequence_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump({'timestamp': datetime.now().isoformat(), 'dry_run': self.dry_run,
                           'sales_days': self.sales_days, 'sales_metric': self.sales_metric,
                           'products': rows, 'hidden_moves': hidden_moves,
                           'log': self.optimization_log},
                          f, indent=2, ensure_ascii=False)
            self.log(f"📄 Report saved: {report_file}")
        except Exception as e:
            self.log(f"⚠️ Could not save report: {e}", "WARNING")

    # ------------------------------------------------------------------ main
    def run(self):
        self.log("🚀 Starting website sequence optimization (v2)...")
        try:
            self.connect()
            products = self.fetch_visible_products()
            if not products:
                self.log("ℹ️ No published products found")
                return False
            has_categ, has_image, has_desc = self.fetch_readiness_sets()
            stocked = self.fetch_stocked_template_ids()
            sales = self.fetch_sales()
            rows = self.rank(products, stocked, has_categ, has_image, has_desc, sales)
            hidden_moves = self.plan_hidden_moves(rows)
            success = self.apply_updates(rows, hidden_moves)
            self.save_report(rows, hidden_moves)
            self.log("🔍 DRY RUN completed - no changes made" if self.dry_run
                     else "🎉 Website sequence optimization completed")
            return success
        except Exception as e:
            self.log(f"❌ Optimization failed: {e}", "ERROR")
            return False


def parse_arguments():
    parser = argparse.ArgumentParser(
        description='Optimize Odoo product website sequences ("Destacado" order)',
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without applying them')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show the top 20 products')
    parser.add_argument('--workers', type=int, default=DEFAULT_WORKERS,
                        help=f'Parallel calls (default {DEFAULT_WORKERS})')
    parser.add_argument('--batch-size', type=int, default=DEFAULT_BATCH,
                        help=f'Products per write call / server action run (default {DEFAULT_BATCH})')
    parser.add_argument('--no-server-action', action='store_true',
                        help='Write visible products one by one instead of through a temporary server action')
    parser.add_argument('--sales-days', type=int, default=DEFAULT_SALES_DAYS,
                        help=f'Sales window in days (default {DEFAULT_SALES_DAYS})')
    parser.add_argument('--sales-metric', choices=['revenue', 'units'], default='revenue',
                        help='Rank sales by revenue (default) or by units sold')
    parser.add_argument('--preview-category', type=int,
                        help='Show the top 20 published products of one eCommerce category '
                             '(e.g. 277 = Pianos digitales)')
    return parser.parse_args()


def main():
    args = parse_arguments()
    print("🎯 Odoo Website Sequence Optimizer v2")
    print("=" * 50)
    if args.dry_run:
        print("🔍 DRY RUN MODE - No changes will be made")
    optimizer = WebsiteSequenceOptimizer(dry_run=args.dry_run, verbose=args.verbose,
                                         workers=args.workers, sales_days=args.sales_days,
                                         sales_metric=args.sales_metric,
                                         preview_category=args.preview_category,
                                         batch_size=args.batch_size,
                                         use_server_action=not args.no_server_action)
    if not optimizer.run():
        sys.exit(1)


if __name__ == "__main__":
    main()
