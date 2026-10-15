# Supply-chain demo data

Synthetic Sage 200-style data for the KDAPT Supply Chain Control Tower demo.
Every company, factory, customer and product name is fictional.

| Piece | Where |
|---|---|
| Demo database | `KDAPT_AX2014_DB_v3` (copy of v2 + schemas `sage`, `kdapt_plan`) |
| ERP-side tables | schema `sage` — written by `generate_sc_data.py` |
| Planning outputs | schema `kdapt_plan` — written by the engine (`supply-planner/app/planner.py`) |
| Planning parameters | `kdapt_plan.planning_parameter` — editable in the Control Tower |
| ModelSet in wren-ui | "Supply Chain" (id 5) on data source "Supply Chain (AX v3)" |

## Rebuild from scratch

```powershell
cd C:\KDAPT\NewMultiModel\DBaccess
python clone_db_v3.py                        # v2 -> v3 (refuses if v3 exists)
cd supply_chain
python generate_sc_data.py --reset --as-of 2026-10-14
python run_planning.py
```

Then wire it into wren-ui (stack running on localhost:3000):

```powershell
python setup_modelset.py            # data source on v3 + "Supply Chain" ModelSet, tables, FK relationships
python seed_knowledge.py 5          # business-definition Instructions + verified example SQL
python check_demo_questions.py 5    # ask the demo questions end to end
```

`--as-of` fixes "today" for the dataset (sales history ends the week before;
open orders and containers run forward from it). The generator is seeded, so
the same `--as-of` reproduces the same data. `--reset` drops and recreates only
the `sage` and `kdapt_plan` schemas, and the script refuses any database whose
name does not end in `_v3`. After `--reset`, re-run planning, then in wren-ui
re-deploy the Supply Chain ModelSet (table structure is unchanged, so models
and relationships carry over).

## Planted storylines

- ~35% of the Christmas range short for peak: Yiwu Festive Decorations
  containers delayed 12–19 days (transshipment at Singapore).
- Two more containers delayed by Felixstowe port congestion.
- Ningbo Hengda Plastics: on-time delivery 93% → ~60% over the last 26 weeks,
  critically short of polypropylene, preferred factory for ~190 SKUs.
- Polypropylene price index +~21% in 3 months; copper rising steadily.
- Single-source A items, excess slow movers, discontinued SKUs still on order.
- Sage's static reorder level (4 × recent weekly sales) misses seasonal ramps.
