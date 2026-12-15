# 🎯 Odoo Website Sequence Optimizer

Automatically optimize your Odoo eCommerce product display order based on completeness and sales performance.

This Python utility analyzes all products in your Odoo instance and intelligently assigns `website_sequence` values, prioritizing products that are active, published, have complete eCommerce information (categories, images, descriptions), and demonstrate strong sales performance.

**Status**: Production Ready | **Python**: 3.7+ | **Version**: 2.0.0

---

## Table of Contents

- [Features](#features)
- [Why Use This Tool](#why-use-this-tool)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [How It Works](#how-it-works)
- [Output & Reports](#output--reports)
- [Troubleshooting](#troubleshooting)
- [Author](#author)

---

## Features

- ✅ **Stock first**: Products available to buy always rank above products without stock
- ✅ **Only what the shop shows**: Ranks active, sellable, published products; archived and unpublished products are not reordered
- ✅ **No shared sequences**: Hidden products sitting inside the visible range are moved out before visible products are written
- ✅ **eCommerce Readiness Criteria**: Public categories, product images and website descriptions (`website_description` or `description_ecommerce`)
- ✅ **Sales Performance**: Revenue or units sold over the last N days, from confirmed orders (`sale.report`)
- ✅ **Dry-Run Mode with category preview**: See the top 20 of any category before writing anything
- ✅ **Single-pass, changed-only updates**: Each product is written once, only if its position changes, best products first
- ✅ **Fast batched writes**: ~1000 products per call (about 50 products/s instead of ~4/s), with automatic retries
- ✅ **Lightweight reads**: Images and descriptions are checked with search domains, never downloaded
- ✅ **Comprehensive Logging**: Detailed file logging and timestamped JSON reports

---

## Why Use This Tool

### The Problem
Many Odoo instances have products ordered randomly or by ID, meaning incomplete or inactive products may appear before ready-to-sell products with complete information.

### The Solution
This optimizer ensures your best products - those that are active, published, have attractive images, complete descriptions, appropriate categories, and good sales history - appear first on your website.

### Benefits
- 📈 **Higher Click-Through Rates**: High-quality products appear first
- 🎯 **Better SEO**: Consistent, quality-based ordering
- ⚡ **Automatic Handling**: Optimizes ALL products, not just published ones
- 📊 **Data-Driven Decisions**: Uses real sales metrics to prioritize

---

## Prerequisites

### System Requirements
- **Python 3.7 or higher** installed on your system
- **pip** (Python package manager)
- Access to create and edit `.env` file

### Odoo Instance Requirements
- **Odoo v14+** (or any version compatible with XML-RPC API)
- **User account** with write permissions on `product.template`
- **API Key authentication** enabled and generated
- Access to the following product fields:
  - `website_sequence` (field to optimize)
  - `website_published` (publication status)
  - `active` (active/inactive status)
  - `public_categ_ids` (eCommerce categories)
  - `image_1920` (product image)
  - `website_description` (website description)
  - `sales_count` (sales counter)

### Network Requirements
- Outbound HTTPS access to your Odoo instance
- Stable internet connection (especially for large databases)

---

## Installation

### Step 1: Clone or Download the Project

```bash
# If using git
git clone <repository-url>
cd "Secuencia sitio web"

# Or manually download and extract files
```

### Step 2: Create Virtual Environment (Recommended)

```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Verify Installation

```bash
python website_sequence_optimizer.py --help
```

You should see the help message with available options.

---

## Configuration

### Generate Odoo API Key

1. Log in to your Odoo instance as administrator
2. Navigate to **Settings > Users & Companies > Users**
3. Select your user account
4. Scroll to the **"Access Tokens"** section
5. Click **"New Token"**
6. Enter a description (e.g., "Sequence Optimizer")
7. **Copy the token value** (only shown once)

### Create .env File

Create a file named `.env` in the project directory with the following content:

```env
ODOO_URL=https://your-instance.odoo.com
ODOO_DB=your_database_name
ODOO_USER=your_username
ODOO_API_KEY=your_api_key
```

**Replace the values**:
- `ODOO_URL`: Full URL of your Odoo instance (include `https://`)
- `ODOO_DB`: Exact name of your database
- `ODOO_USER`: Your username or email
- `ODOO_API_KEY`: The token you generated in the previous step

### Important Security Notes

- ⚠️ **NEVER** commit the `.env` file to version control (Git)
- ⚠️ Keep your API Key secure - regenerate if exposed
- ⚠️ Verify URL format includes the protocol (`https://`)
- ✅ The `.gitignore` file is already configured to protect `.env`

---

## Usage

### Basic Usage

```bash
python website_sequence_optimizer.py
```

This will run the complete optimization and apply changes to your Odoo instance.

### Dry-Run Mode

```bash
python website_sequence_optimizer.py --dry-run
```

Preview all changes without applying them. **Always recommended for first run.**

### Verbose Mode

```bash
python website_sequence_optimizer.py --verbose
```

Display extended logging with detailed eCommerce readiness metrics.

### Recommended Combination (First Run)

```bash
python website_sequence_optimizer.py --dry-run --verbose
```

This allows you to see exactly what changes will be made before applying them.

### Command-Line Options

| Option | Short Form | Description |
|--------|------------|-------------|
| `--dry-run` | - | Preview changes without applying them to Odoo |
| `--verbose` | `-v` | Show the top 20 products of the ranking |
| `--sales-metric revenue\|units` | - | Rank sales by revenue (default) or by units sold |
| `--sales-days N` | - | Sales window in days (default 365) |
| `--workers N` | - | Parallel calls (default 2) |
| `--batch-size N` | - | Products per write call / server action run (default 1000) |
| `--no-server-action` | - | Write visible products one by one instead of through a temporary server action (slow) |
| `--preview-category ID` | - | Show the top 20 published products of one eCommerce category (e.g. `277` = Pianos digitales) |

### Recommended Workflow

```bash
# 1. First time: preview with verbose
python website_sequence_optimizer.py --dry-run --verbose

# 2. Review the output and generated JSON report

# 3. If everything looks good, run to apply changes
python website_sequence_optimizer.py --verbose

# 4. Verify some products in Odoo to confirm
```

---

## How It Works

### Processing Flow

```
1. Connect to Odoo with API Key authentication
   ↓
2. Read the products visible in the shop (active, sellable, published) — light fields only
   ↓
3. Check categories, images and descriptions with search domains
   ↓
4. Read stock (stock.quant) and sales of the last N days (sale.report)
   ↓
5. Sort products by the ranking criteria
   ↓
6. Assign sequences spaced by 10 (10, 20, 30, ...)
   ↓
7. Move hidden products (archived, unpublished, not sellable) whose sequence
   falls inside the visible range to the end of the database
   ↓
8. Write only the visible products whose sequence changes, best products first
   ↓
9. Generate JSON report and update log file
```

### Ranking Criteria

Visible products are sorted by these criteria in order; each one only breaks ties of the previous one.

1. **Available to buy.** A product is available if any internal location, in any warehouse of any company (including the Dropshipping warehouse), holds a positive quantity; if it doesn't track inventory (services, consumables); or if it allows ordering when out of stock. Negative stock in one location doesn't cancel out positive stock in another. **Every available product ranks above every product without stock.**
2. **eCommerce readiness**: number of criteria met out of 3 — public category, image, website description.
3. **Sales**, last `--sales-days` days of confirmed orders:
   - `--sales-metric revenue` (default): revenue (tax excluded), then units
   - `--sales-metric units`: units, then revenue
4. **List price**, higher first, so products without sales history don't default to the cheapest items.

If `sale.report` can't be grouped, the script falls back to the `sales_count` field.

### Example

```
Roland RP-107        available · 3/3 · 14,355 € · 22 units  → 10
Carrillón Ángel      available · 3/3 ·  1,145 € · 49 units  → 20
Juglar JP-40 strings available · 3/3 ·  1,004 € · 222 units → 30
Roland FP-10         no stock  · 3/3 ·  3,087 € · 11 units  → after all available products
```

With `--sales-metric units` the strings would come first.

### Hidden Products and Shared Sequences

Archived, unpublished or non-sellable products are not reordered, but they must never share a number with a visible product. If 4,000 visible products occupy sequences 10–40,000 and an archived product has sequence 625, it is moved **before** any visible product is written: every hidden product inside the visible range is moved after the highest sequence in the database, in blocks of `--batch-size` that share one number per block (they are never shown, so they don't need their own number; blocks keep the rough original order). Hidden products already outside the range are not touched. If any of these moves fails, visible products are not written in that run.

### Why Batched Writes?

Every XML-RPC call checks the API key, and Odoo makes that check deliberately slow (around one second per call). The write itself takes only ~20–50 ms. One call per product therefore runs at ~4 products/s.

- **Hidden products** share one number per block, so each block is a single `write()`.
- **Visible products** each need their own number. The script creates a small server action, **Website Sequence Optimizer (script)**, runs it once per block of `--batch-size` products with the new numbers in its context, and deletes it at the end. This needs a user allowed to create server actions (Settings / Administration). If it can't be created, the script falls back to one write per product.

### Why Single-Pass Updates?

`website_sequence` has no uniqueness constraint, so products can be written directly to their final position. Version 1 first moved every product to a temporary sequence and then to its final one: twice the writes, and during the whole run the shop showed a scrambled order (products already moved sank to the bottom). Version 2 writes each product once, only when its position changes, starting with the best products, so the top of every category is correct within minutes and later runs only touch what moved.

---

## Output & Reports

### Log File

**Filename**: `website_sequence_optimization.log`

- Contains timestamped entries of all operations
- **Append-only mode**: Previous runs are preserved
- Useful for audit trail and debugging
- Includes: connection, data fetching, calculations, updates, errors

**Example Log Entries**:
```
[2025-11-26 14:30:45] INFO: 🚀 Starting website sequence optimization...
[2025-11-26 14:30:46] INFO: 🔗 Connecting to Odoo...
[2025-11-26 14:30:47] INFO: ✅ Connected successfully to Odoo as user ID: 2
[2025-11-26 14:30:47] INFO: ✅ Server version: 16.0
[2025-11-26 14:30:48] INFO: 📋 Fetching ALL products (active and inactive)...
[2025-11-26 14:30:50] INFO: 📊 Total products in database: 31,312
```

### JSON Report

**Filename**: `website_sequence_report_YYYYMMDD_HHMMSS.json`

Contains detailed optimization results with the following fields:

- `timestamp`: ISO date and time of execution
- `sales_days` / `sales_metric`: Settings used for the run
- `products`: Array with every visible product in ranking order
- `hidden_moves`: Hidden products moved out of the visible range (`id`, `name`, `current_sequence`, `new_sequence`)
  - For each product: `id`, `name`, `current_sequence`, `new_sequence`, `is_change`, `available`, `criteria_met`, `revenue`, `units`, `list_price`
- `log`: Complete execution log

### Console Output

During execution you'll see:

- **Progress indicators** with real-time emojis
- **Summary statistics**:
  - Products visible in the shop
  - Products with categories, images, descriptions
  - Products with stock and with sales data
  - Hidden products moved out of the visible range
  - Products with sequence changes, write speed and time left
- **Product preview** (with `--verbose` or `--preview-category`):
  - Top 20 products with their new sequence
  - Revenue and units sold, criteria met (X/3), and `[sin stock]` flag
- **Warnings or errors** encountered during processing

---

## Troubleshooting

### Common Issues

#### 1. "Missing environment variables: ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY"

**Cause**: `.env` file not found or incomplete

**Solution**:
- Verify that the `.env` file exists in the project directory
- Ensure it contains all 4 required variables
- Check that there are no spaces around the `=` sign
- File must be named exactly `.env` (not `.env.txt`)

#### 2. "Authentication failed. Check your API key and credentials."

**Cause**: Invalid API key, username, or database name

**Solution**:
- Regenerate your API key in Odoo (Settings > Users > your user > Access Tokens)
- Verify username/email is correct
- Confirm database name is exact (case-sensitive)
- Ensure URL includes `https://` and the correct domain
- **Note**: Password authentication is NOT supported; you must use API Key

#### 3. "User does not have write permissions on product.template"

**Cause**: Odoo user account lacks write access to products

**Solution**:
- Ask Odoo admin to grant "Product Manager" or higher role to your user
- Or create a dedicated admin user with full permissions
- Verify user is not restricted to specific companies/warehouses

#### 4. Script Is Slow

**Cause**: Each write is one XML-RPC call; speed depends on the server and the network

**Solution**:
- Only products whose position changes are written; later runs are much faster than the first one
- Increase `--workers` (e.g. 6–8) if the server handles it; lower it if you see timeouts or 502 errors
- Run during off-peak hours

#### 5. "❌ product X: ..." in the log

**Cause**: The write failed for a specific product (network errors are retried 3 times)

**Solution**:
- Check Odoo server status
- Look for conflicting rules/constraints on `website_sequence`
- Run again: only the products still out of place are written
- Review the full error message in the log file

#### 6. Some Products Not Getting Optimized

**Cause**: Products might have readonly `website_sequence` field, missing fields, or constraints

**Solution**:
- Check product configuration in Odoo
- Verify field customizations don't restrict updates
- Look for records that failed in error logs
- Can investigate specific products in Odoo UI

### General Debugging

1. Run with `--verbose` flag for detailed output
2. Check log file: `website_sequence_optimization.log`
3. Check JSON report for specific product details
4. Run with `--dry-run` first to see what would change
5. Verify credentials in `.env` file

### Getting Help

If you need additional assistance:
- Include complete error messages and relevant log entries
- Share console output and JSON report (sanitize sensitive info)
- Describe your Odoo version and database size
- Provide steps to reproduce the issue
- Contact: **gomex1994@gmail.com**

---

## Author

```
Developed by: Álvaro Gómez
Contact: gomex1994@gmail.com
Version: 1.0.0
Date: November 2025
```

---

**Note**: For bug reports, feature requests, or contributions, please contact **gomex1994@gmail.com**
