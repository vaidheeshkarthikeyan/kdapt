CREATE VIEW "AX_DB"."ACCOUNT_ACTIVITY_VIEW" AS
 WITH account_activity AS (
         SELECT ma."MAINACCOUNTID" AS main_account_number,
            ma."NAME" AS account_name,
            date_part('year'::text, lj."TRANSDATE"::date) AS year,
            sum(lj."AMOUNTCURDEBIT") AS total_amount,
            count(*) AS total_transactions
           FROM "AX_DB"."LedgerJournalTrans" lj
             JOIN "AX_DB"."DimensionAttributeValueCombination" davc ON lj."LEDGERDIMENSION" = davc."RECID"
             JOIN "AX_DB"."MainAccount" ma ON davc."MAINACCOUNT" = ma."RECID"
          WHERE lj."TRANSDATE" IS NOT NULL
          GROUP BY ma."MAINACCOUNTID", ma."NAME", (date_part('year'::text, lj."TRANSDATE"::date))
        )
 SELECT a.main_account_number,
    a.account_name,
    sum(a.total_transactions) AS total_usage,
    sum(a.total_amount) AS total_value,
    sum(
        CASE
            WHEN a.year = 2022::double precision THEN a.total_amount
            ELSE 0::double precision
        END) AS "2022_value",
    sum(
        CASE
            WHEN a.year = 2023::double precision THEN a.total_amount
            ELSE 0::double precision
        END) AS "2023_value",
    sum(
        CASE
            WHEN a.year = 2024::double precision THEN a.total_amount
            ELSE 0::double precision
        END) AS "2024_value",
    sum(
        CASE
            WHEN a.year = 2025::double precision THEN a.total_amount
            ELSE 0::double precision
        END) AS "2025_value",
    sum(
        CASE
            WHEN a.year = 2026::double precision THEN a.total_amount
            ELSE 0::double precision
        END) AS "2026_value"
   FROM account_activity a
  GROUP BY a.main_account_number, a.account_name
  ORDER BY (sum(a.total_transactions)) DESC
 LIMIT 25;

CREATE VIEW "AX_DB"."GL_REV_EXP_VIEW" AS
 WITH account_activity AS (
         SELECT ma."MAINACCOUNTID" AS main_account_number,
            ma."NAME" AS account_name,
            date_part('year'::text, lj."TRANSDATE"::date) AS year,
            sum(COALESCE(lj."AMOUNTCURDEBIT", 0::double precision)) AS total_debit,
            sum(COALESCE(lj."AMOUNTCURCREDIT", 0::double precision)) AS total_credit,
            count(*) AS total_transactions,
            davc."DISPLAYVALUE" AS dimension_displayvalue
           FROM "AX_DB"."LedgerJournalTrans" lj
             JOIN "AX_DB"."DimensionAttributeValueCombination" davc ON lj."LEDGERDIMENSION" = davc."RECID"
             JOIN "AX_DB"."MainAccount" ma ON davc."MAINACCOUNT" = ma."RECID"
          WHERE lj."TRANSDATE" IS NOT NULL
          GROUP BY ma."MAINACCOUNTID", ma."NAME", davc."DISPLAYVALUE", (date_part('year'::text, lj."TRANSDATE"::date))
        ), classified_accounts AS (
         SELECT a.main_account_number,
            a.account_name,
            a.year,
            a.total_transactions,
            a.total_debit,
            a.total_credit,
            a.dimension_displayvalue,
                CASE
                    WHEN a.main_account_number::text ~~ '4%'::text OR a.main_account_number::text ~~ '5%'::text THEN 'Revenue'::text
                    WHEN a.main_account_number::text ~~ '6%'::text OR a.main_account_number::text ~~ '7%'::text THEN 'Expense'::text
                    ELSE 'Other'::text
                END AS account_type,
            a.total_credit - a.total_debit AS net_value
           FROM account_activity a
        )
 SELECT c.main_account_number,
    c.account_name,
    c.account_type,
    sum(c.total_transactions) AS total_usage,
    sum(c.total_debit) AS total_debits,
    sum(c.total_credit) AS total_credits,
    sum(c.net_value) AS net_value,
    sum(
        CASE
            WHEN c.year = 2022::double precision THEN c.net_value
            ELSE 0::double precision
        END) AS "2022",
    sum(
        CASE
            WHEN c.year = 2023::double precision THEN c.net_value
            ELSE 0::double precision
        END) AS "2023",
    sum(
        CASE
            WHEN c.year = 2024::double precision THEN c.net_value
            ELSE 0::double precision
        END) AS "2024",
    sum(
        CASE
            WHEN c.year = 2025::double precision THEN c.net_value
            ELSE 0::double precision
        END) AS "2025",
    sum(
        CASE
            WHEN c.year = 2026::double precision THEN c.net_value
            ELSE 0::double precision
        END) AS "2026"
   FROM classified_accounts c
  GROUP BY c.main_account_number, c.account_name, c.account_type
  ORDER BY c.account_type, (abs(sum(c.net_value))) DESC
 LIMIT 100;