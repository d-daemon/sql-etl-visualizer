-- Aggregate balances per segment for reporting
CREATE OR REPLACE TABLE MART.SEGMENT_BALANCE_SUMMARY AS
SELECT
  c.segment,
  COUNT(DISTINCT l.cust_id) AS num_customers,
  SUM(l.balance) AS total_balance
FROM STG.CUST_ACCT_LINK l
JOIN RAW.CUSTOMER_BASE c
  ON l.cust_id = c.cust_id
GROUP BY 1;
