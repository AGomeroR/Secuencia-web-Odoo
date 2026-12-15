# Changelog

All notable changes to the Odoo Website Sequence Optimizer will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-15

### Changed
- Only products visible in the shop (active, sellable, published) are ranked (~22k instead of ~60k products)
- Hidden products (archived, unpublished, not sellable) whose sequence falls inside the visible range are moved after the highest sequence first, so no visible product shares its number with a hidden one; hidden products outside the range are untouched
- Single write per product, only when the sequence changes, in ranking order (best products first) — no more two-phase move to temporary sequences that scrambled the shop during the whole run
- Batched writes: hidden products move in blocks sharing one number (one `write()` per block); visible products are written through a temporary server action run once per block of `--batch-size` (default 1000) — about 50 products/s instead of ~4/s, since each XML-RPC call pays the slow API-key check. `--no-server-action` falls back to one write per product; `--workers` (default 2) runs blocks in parallel; retries on network errors
- Images and descriptions are checked with search domains instead of downloading every `image_1920`
- Description check covers both `website_description` and `description_ecommerce` (Odoo 17+)
- Sales from `sale.report` over the last 365 days (`--sales-days`), ranked by revenue (default) or units (`--sales-metric units`), then list price; falls back to `sales_count` if needed
- Products that allow ordering when out of stock count as available
- Sort by a tuple of criteria instead of additive magic numbers
- Sequences spaced by 10 so a product can be placed by hand between two others
- `--preview-category ID` shows the top 20 of one category in dry-run

## [1.0.0] - 2025-11-26

### Added
- Initial release of Odoo Website Sequence Optimizer
- Intelligent 4-tier priority system (Active+Published, Active, Published, Inactive)
- eCommerce readiness scoring (categories, images, descriptions)
- Sales performance tie-breaker integration
- Two-phase update mechanism to avoid sequence conflicts
- Dry-run mode for safe preview of changes
- Verbose logging mode for detailed execution insights
- Batch processing for large product datasets (500 products per batch)
- Comprehensive logging to file (website_sequence_optimization.log)
- JSON report generation with timestamped filenames
- API key authentication for Odoo XML-RPC connection
- Environment variable configuration via .env file
- Automatic permission verification before updates
- Error recovery and detailed error logging

### Features
- Processes ALL products (active and inactive) for complete optimization
- Calculates priority scores based on multiple criteria
- Real-time progress indicators with emoji feedback
- Detailed statistics and breakdown by status and criteria
- Preview of top priority products in verbose mode
- Support for databases with 10,000+ products

### Documentation
- Comprehensive README in Spanish (README_ES.md)
- Comprehensive README in English (README.md)
- Python dependencies specification (requirements.txt)
- Git ignore configuration (.gitignore)
- This changelog file (CHANGELOG.md)

### Author
Developed by Álvaro Gómez (gomex1994@gmail.com)

---

## Future Enhancements (Planned)

### Potential Features
- Scheduled execution support (cron integration)
- Email notifications for optimization runs
- Custom scoring weight configuration
- Multi-company support
- Category-specific optimization
- Export/import of optimization configurations
- Web UI dashboard for monitoring
- Performance metrics and analytics

---

**Note**: For bug reports, feature requests, or contributions, please contact gomex1994@gmail.com
