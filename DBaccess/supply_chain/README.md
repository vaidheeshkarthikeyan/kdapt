# Wholesale demo: Harbor & Hearth Home Goods (Sage-style)

Synthetic Sage-style ERP data for the KDAPT Supply Chain Control Tower and the
"Wholesale (Sage)" ModelSet. Harbor & Hearth Home Goods is a fictional US
homewares importer in New Jersey. It buys from about 22 factories (mostly
Asia, plus Mexican nearshore suppliers) and sells to US retailers. All money is
USD. Every company, factory, customer and product name is fictional.

> Sage 200 isn't sold in the US. When presenting, call this a Sage 100/X3-style
> dataset. The table names stay as they are.

| Piece | Where |
|---|---|
| Demo database | `kdapt_demo` in the `demo-db` container (schemas `sage`, `kdapt_plan`) |
| ERP-side tables | schema `sage`, written by `generate_sc_data.py` (catalog in `catalog.py`) |
| Planning outputs | schema `kdapt_plan`, written by the engine (`supply-planner/app/planner.py`) via `run_planning.py` or the Control Tower |
| Planning parameters | `kdapt_plan.planning_parameter`, editable in the Control Tower |
| Knowledge and demo script | `knowledge.py` (instructions, verified SQL, demo questions) |
| ModelSet in wren-ui | "Wholesale (Sage)" on data source "KDAPT Demo (local)" |

## Rebuild

From `DBaccess/`, with the Docker stack running:

```powershell
python build_demo.py --verticals wholesale --as-of 2026-11-20 --reset
```

That one command generates the data, runs planning, creates or refreshes the
ModelSet, seeds the knowledge and asks the demo questions end to end. To run
only some steps, use `--steps generate,setup,knowledge,check`. After table
changes, add `--recreate-modelset`.

`--as-of` sets "today" for the dataset: sales history ends the week before,
and open orders, containers and receivables run forward from it. Build with
the demo date, or the day before it. The generator is seeded, so the same
`--as-of` reproduces the same data.

`kdapt_plan` belongs to the `demo_reader` login. The Control Tower's planning
runs connect with wren-ui's data-source login and rebuild those tables.

## Planted storylines

- **Christmas shortages:** about 35% of the Christmas range is short for peak, because containers from Yiwu Festive Decorations are 12–19 days late (transshipment at Singapore).
- **Port congestion:** two more containers are delayed by congestion at Savannah.
- **Failing factory:** Ningbo Hengda Plastics' on-time delivery fell from about 82% to about 62% over the last 26 weeks. It is critically short of polypropylene and is the preferred factory for about 190 SKUs.
- **Material prices:** the polypropylene price index is up about 21% in 3 months, and copper is rising steadily.
- **Assortment risks:** single-source A items, excess slow movers, and discontinued SKUs still on order.
- **Reorder rule gap:** Sage's static reorder level (4 × recent weekly sales) misses seasonal ramps.
- **Receivables:** ValueCorner Retail Group stopped paying on time about 7 months ago. It has about $365k overdue in the 31–60, 61–90 and 90+ day buckets and is the only account on credit hold.
