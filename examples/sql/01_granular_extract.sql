-- Extract raw customer and account data from source systems
CREATE OR REPLACE TABLE RAW.CUSTOMER_BASE AS
SELECT
  cust_id,
  name,
  segment,
  CURRENT_DATE() AS extract_dt
FROM SOURCE_SYSTEM.CUSTOMERS;

CREATE OR REPLACE TABLE RAW.ACCOUNT_BASE AS
SELECT
  acct_id,
  cust_id,
  acct_type,
  balance,
  CURRENT_DATE() AS extract_dt
FROM SOURCE_SYSTEM.ACCOUNTS;
