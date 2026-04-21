# Demo Script

## 0:00-0:45

Introduce the enterprise problem: upstream ETL changes silently break dashboards, reports, and customer experiences, and teams lose hours tracing impact manually.

## 0:45-1:30

Open `/user/1` and `/user/2`. Show Priya and Marcus have distinct spending patterns driven by the same ETL pipeline.

## 1:30-2:30

Open `/admin`. Load the primary scenario: `I renamed amount to amt in raw_transactions`. Parse it, preview the structured change, and apply it to the source.

## 2:30-3:30

Show the dependency graph turning red, the blast radius panel listing impacted nodes and dashboards, and the Codex Trace panel narrating the workflow.

## 3:30-4:30

Generate fixes. Compare the three strategies, open the diff for `PROPAGATE`, and call out confidence and risk.

## 4:30-5:30

Apply the fix. Show snapshot creation, real file edits, pytest results, and the pipeline returning to healthy.

## 5:30-6:30

Show rollback, then re-apply the fix. Close by showing the reusable adoption package: Codex skill, MCP server, plugin scaffold, and GitHub workflow.
