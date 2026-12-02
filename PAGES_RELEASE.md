# DealLens Pages releases

GitHub Pages is configured to publish `main` from the repository root in both repositories.

| Site | Publishing repository |
| --- | --- |
| `https://agel-uk.github.io/` | `Agel-uk/Agel-uk.github.io` |
| `https://agel-uk.github.io/deallens-ai/` | `Agel-uk/deallens-ai` |

The guides and sitemap use the root site as canonical. A source merge updates the project URL. Root publication requires a separate change in the root publisher. Port the intended changes by file or patch and preserve publisher-specific navigation, analytics, service worker scope and verification files.

Before merging, run the relevant repository suite and confirm GitHub Actions passes for the proposed revision. After merging, confirm that the Pages build reports the merge revision as built. Fetch the root canonical URLs and verify the changed markup, asset responses, calculator behavior, retailer destinations and sitemap. Use Associates Central and Search Console for attribution, indexing and performance evidence.
