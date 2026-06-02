# openalex-mcp

An MCP server for the [OpenAlex](https://openalex.org) scholarly-papers API. Search the literature, pull metadata and reconstructed abstracts, and extract the full text of open-access papers — all from your MCP client.

## What it does

- **Search OpenAlex** for scholarly works using a query string and OpenAlex's raw filter syntax.
- **Fetch metadata** for any work, including authors, venue, year, citation counts, and a reconstructed abstract.
- **Download and extract full text** from open-access PDFs. When a paper is paywalled or no open-access PDF is available, the server gracefully returns the abstract and metadata instead of failing.

## Tools

### `search_works`

Search OpenAlex for works matching a query.

- `query` (string) — free-text search terms.
- `filters` (string, optional) — raw OpenAlex filter syntax, comma-separated. For example: `is_oa:true,from_publication_date:2020-01-01`.
- `per_page` (int, optional) — number of results to return.

Example:

```
search_works(query="graph neural networks", filters="is_oa:true,from_publication_date:2020-01-01", per_page=10)
```

### `get_work`

Fetch full metadata and the reconstructed abstract for a single work.

- `work_id` (string) — an OpenAlex work ID (e.g. `W2741809807`) or a DOI.

Example:

```
get_work(work_id="W2741809807")
```

### `fetch_pdf`

Resolve a work's open-access PDF, download it, and extract the full text. If the paper is paywalled or has no open-access copy, the abstract is returned instead.

- `work_id` (string) — an OpenAlex work ID or DOI.

Example:

```
fetch_pdf(work_id="W2741809807")
```

## Install / run

Run directly with [uvx](https://docs.astral.sh/uv/) — no manual install required:

```bash
uvx --from git+https://github.com/rpaszekdev/openalex-mcp.git openalex-mcp
```

## MCP client configuration

Add the following to your MCP client's server config:

```json
{
  "mcpServers": {
    "openalex": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/rpaszekdev/openalex-mcp.git",
        "openalex-mcp"
      ],
      "env": {
        "OPENALEX_API_KEY": "your-openalex-api-key",
        "OPENALEX_MAILTO": "you@example.com"
      }
    }
  }
}
```

Both environment variables are optional:

- `OPENALEX_API_KEY` — sent as a Bearer token if set.
- `OPENALEX_MAILTO` — your email for the OpenAlex polite pool (recommended for faster, more reliable responses).

## Get a free OpenAlex API key

OpenAlex offers a free API key at [openalex.org/settings/api](https://openalex.org/settings/api) ($1/day of free usage). The key is optional — you can also use the polite pool simply by setting `OPENALEX_MAILTO` to your email address.

## Limitations

Only **open-access** papers can be downloaded and read in full. For closed or paywalled works, OpenAlex does not provide a downloadable PDF, so `fetch_pdf` returns the available metadata and reconstructed abstract only.

## License

MIT
