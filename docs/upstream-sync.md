# Upstream compatibility merge

On 2026-12-08, this fork merged `atilaahmettaner/tradingmcp` at
`898ccd33fcefedd9df80b4bc111e35a81adc8938` into the fork based on
`0095454757523db64b94b3f194ef5660fdb9f5b6`.

Upstream renamed `tradingview-mcp` to `tradingmcp` and replaced its history
with a root commit (`a8793a399aa27b2aa6444955341fada97d908a2e`) plus a
contributor-credit commit. The root commit says it combines 192 earlier
commits. A normal merge has no common ancestor. This compatibility merge
records the new upstream history as a second parent while resolving from
the fork's existing tree.

The merge imports upstream contributor credits, explicit package discovery,
and the manual MCP Registry workflow's publish/retire controls. Package
discovery uses this fork's existing module name. The registry workflow
retains this fork's checkout action version; it runs only when manually
dispatched. No registry entry is published or retired by this merge.

Review of the shared service functions and retained tool functions found
their fixes already present in the fork. Remaining service differences
are branding, comments, and User-Agent strings. Those changes are not
required for the compatibility merge.

Upstream 1.0.0 removes 26 tools, the exchange resource, and their supporting
data/dependencies, and renames the package, imports, and command without
aliases. Those breaking changes are excluded to preserve this fork's
39-tool catalog, frozen descriptors/results, Docker/stdio launch contracts,
Lambda implementation, native AWS observability, CloudFormation templates,
and verification evidence. The fork keeps its existing package version.

Upstream's new PyPI release workflow is excluded because it targets the
renamed package and upstream's separately configured trusted publisher.
Future upstream merges can use this merge's second parent as their common
ancestor and must continue to account for these compatibility decisions.

Validation: 725 unit and local contract tests passed, including the frozen
catalog/results and original stdio/HTTP transports. The native Docker image
test was excluded. A built wheel contains the expected package, all source
modules and exchange lists, and the existing CLI entry point. Mock publisher
checks verified the manual workflow gates, rejection of retiring the current
entry, and quoted argument handling. No cloud or registry operation was run.
