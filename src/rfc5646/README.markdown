# rfc5646

Use `rfc5646` to validate and canonicalize BCP 47 language tags and look up
language, script, country, and region codes.

- [Language tags and IANA subtags](subtag/README.markdown)
- [Language codes and groups](language/README.markdown)
- [Script codes](script/README.markdown)
- [Country and geography codes](geography/README.markdown)

## Locale reference files

The package includes the reference snapshots.

From the repository root, run:

- `make refresh.data` to update them
- or `make refresh.data DATA_ARGS=--help` to see the available options.

See the [data sources and licensing audit](../../LICENSES/README.markdown#data-sources).
