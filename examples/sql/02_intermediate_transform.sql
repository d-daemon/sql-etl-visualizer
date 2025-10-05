-- Join customer and account tables to produce customer-account linkage
CREATE OR REPLACE TABLE STG.CUST_ACCT_LINK AS
WITH active_customers AS (
  SELECT cust_id
  FROM RAW.CUSTOMER_BASE
  WHERE segment IS NOT NULL
)
SELECT
  a.cust_id,
  b.acct_id,
  b.balance,
  b.acct_type
FROM active_customers a
JOIN RAW.ACCOUNT_BASE b
  ON a.cust_id = b.cust_id;
