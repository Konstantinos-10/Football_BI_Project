import soccerdata as sd
from pathlib import Path

def fetch_wc_2022_matches():
    fb = sd.FBref(
        leagues="Big 5 European Leagues Combined",
        seasons=2022
    )
    matches = fb.read_schedule()
    return matches

if __name__ == "__main__":
    df = fetch_wc_2022_matches()
    print(df.head())
    print("Rows:", len(df))

    out = Path(__file__).resolve().parents[1] / "data" / "raw"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "big5_combined.csv", index=False)
    print("Saved:", out / "big5_combined.csv")

