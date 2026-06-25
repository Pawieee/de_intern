import pandas as pd
import numpy as np
from ydata_profiling import ProfileReport

# Load data
user_referrals = pd.read_csv("./datasets/user_referrals.csv")
user_referral_logs = pd.read_csv("./datasets/user_referral_logs.csv")
user_logs = pd.read_csv("./datasets/user_logs.csv")
user_referral_statuses = pd.read_csv("./datasets/user_referral_statuses.csv")
referral_rewards = pd.read_csv("./datasets/referral_rewards.csv")
paid_transactions = pd.read_csv("./datasets/paid_transactions.csv")
lead_logs = pd.read_csv("./datasets/lead_log.csv")


# for data profiling
dataframes = {
    "user_referrals": user_referrals,
    "user_referral_logs": user_referral_logs,
    "user_logs": user_logs,
    "user_referral_statuses": user_referral_statuses,
    "referral_rewards": referral_rewards,
    "paid_transactions": paid_transactions,
    "lead_logs": lead_logs,
}

for name, df in dataframes.items():
    print(f"\nProfiling for {name}.csv")
    profile = ProfileReport(df, title=name + " report", minimal=True)
    profile.to_file(f"./reports/{name}_report.html")

# contains duplicated rows, drop
user_logs = user_logs.drop("id", axis=1)
user_logs = user_logs.drop_duplicates()

# turn days to int
referral_rewards["reward_value"] = referral_rewards["reward_value"].apply(
    lambda x: int(x.split()[0])
)

# drop status col, serves no purpose and dedup
lead_logs = lead_logs.drop(["id", "current_status"], axis=1)
lead_logs = lead_logs.drop_duplicates()

# merge data
denorm = (
    pd.merge(
        user_referrals,
        user_logs,
        how="left",
        left_on="referrer_id",
        right_on="user_id",
        suffixes=("", "_ul"),
    )
    .merge(
        user_referral_logs,
        how="left",
        left_on=["referral_id", "updated_at"],
        right_on=["user_referral_id", "created_at"],
        suffixes=("", "_url"),
    )
    .merge(
        referral_rewards,
        how="left",
        left_on="referral_reward_id",
        right_on="id",
        suffixes=("", "_rr"),
    )
    .merge(
        user_referral_statuses,
        how="left",
        left_on="user_referral_status_id",
        right_on="id",
        suffixes=("", "_urs"),
    )
    .merge(paid_transactions, how="left", on="transaction_id", suffixes=("", "_pt"))
    .merge(
        lead_logs,
        how="left",
        left_on="referee_id",
        right_on="lead_id",
        suffixes=("", "_ll"),
    )
)


# convert time
def convert_to_local(dt_val, tz_str):
    if pd.isna(dt_val) or pd.isna(tz_str):
        return pd.to_datetime(dt_val)
    try:
        dt = pd.to_datetime(dt_val)
        if dt.tzinfo is None:
            dt = dt.tz_localize("UTC")  # rollback to UTC
        return dt.tz_convert(tz_str).tz_localize(None)
    except Exception:
        return pd.to_datetime(dt_val)


denorm["referral_at"] = denorm.apply(
    lambda r: convert_to_local(r["referral_at"], r["timezone_homeclub"]), axis=1
)
denorm["membership_expired_date"] = denorm.apply(
    lambda r: convert_to_local(r["membership_expired_date"], r["timezone_homeclub"]),
    axis=1,
)
denorm["transaction_at"] = denorm.apply(
    lambda r: convert_to_local(r["transaction_at"], r["timezone_transaction"]), axis=1
)
denorm["created_at"] = denorm.apply(
    lambda r: convert_to_local(r["transaction_at"], r["timezone_transaction"]), axis=1
)
denorm["updated_at"] = denorm.apply(
    lambda r: convert_to_local(r["transaction_at"], r["timezone_transaction"]), axis=1
)
if "created_at_ll" in denorm.columns:
    denorm["created_at_ll"] = denorm.apply(
        lambda r: convert_to_local(r["created_at_ll"], r["timezone_location"]), axis=1
    )


# Initcap
str_cols = denorm.select_dtypes(include=["object", "string"]).columns
cols_to_exclude = ["homeclub"] + [c for c in str_cols if "timezone" in c.lower()]

for col in str_cols:
    if col not in cols_to_exclude:
        denorm[col] = denorm[col].apply(
            lambda x: x.title() if isinstance(x, str) else x
        )


# referral source
conditions = [
    denorm["referral_source"] == "User Sign Up",
    denorm["referral_source"] == "Draft Transaction",
    denorm["referral_source"] == "Lead",
]

choices = [
    "Online",
    "Offline",
    denorm["source_category"] if "source_category" in denorm.columns else None,
]

denorm["referral_source_category"] = np.select(conditions, choices, default=None)


# fraud logic
def detect_fraud(row):
    # get reward value first
    reward_val = row["reward_value"] if pd.notna(row["reward_value"]) else 0
    has_reward = reward_val > 0
    status = row.get("description", "")
    has_tx = pd.notna(row["transaction_id"])

    # check invalids
    if has_reward and status != "Berhasil":
        return False
    if has_reward and not has_tx:
        return False
    if not has_reward and has_tx:
        return False
    if status == "Berhasil" and not has_reward:
        return False

    if has_tx and pd.notna(row["transaction_at"]) and pd.notna(row["referral_at"]):
        if row["transaction_at"] < row["referral_at"]:
            return False

    # valid conditions
    if has_reward and status == "Berhasil":
        # Because Initcap was applied, check for title-cased "Paid" and "New"
        con_4 = row.get("transaction_status") == "Paid"
        con_5 = row.get("transaction_type") == "New"

        con_6_con_7 = False
        if has_tx and pd.notna(row["transaction_at"]) and pd.notna(row["referral_at"]):
            is_after = row["transaction_at"] > row["referral_at"]
            is_same_month = (
                row["transaction_at"].year == row["referral_at"].year
            ) and (row["transaction_at"].month == row["referral_at"].month)
            con_6_con_7 = is_after and is_same_month

        con_8 = False
        if pd.notna(row["membership_expired_date"]) and pd.notna(row["referral_at"]):
            con_8 = row["membership_expired_date"] > row["referral_at"]

        con_9 = row.get("is_deleted") == False
        con_10 = row.get("is_reward_granted") == True

        if con_4 and con_5 and con_6_con_7 and con_8 and con_9 and con_10:
            return True

    if not has_reward and status in ["Menunggu", "Tidak Berhasil"]:
        return True

    return False


denorm["is_business_logic_valid"] = denorm.apply(detect_fraud, axis=1)


# generate unique id
denorm["referral_details_id"] = range(1, len(denorm) + 1)

# rename cols
rename_mapping = {
    "name": "referrer_name",
    "phone_number": "referrer_phone_number",
    "homeclub": "referrer_homeclub",
    "description": "referral_status",
    "reward_value": "num_reward_days",
    "created_at": "reward_granted_at",
}

denorm_final = denorm.rename(columns=rename_mapping)

# final requirement cols
final_columns = [
    "referral_details_id",
    "referral_id",
    "referral_source",
    "referral_source_category",
    "referral_at",
    "referrer_id",
    "referrer_name",
    "referrer_phone_number",
    "referrer_homeclub",
    "referee_id",
    "referee_name",
    "referee_phone",
    "referral_status",
    "num_reward_days",
    "transaction_id",
    "transaction_status",
    "transaction_at",
    "transaction_location",
    "transaction_type",
    "updated_at",
    "reward_granted_at",
    "is_business_logic_valid",
]

for col in final_columns:
    if col not in denorm_final.columns:
        denorm_final[col] = None

output_report = denorm_final[final_columns]

# export to csv
output_report.to_csv("./reports/business_logic_report.csv", index=False)
print("\nFinal report successfully generated at './reports/business_logic_report.csv'")
