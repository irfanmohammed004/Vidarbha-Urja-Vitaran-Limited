import pandas as pd

df = pd.read_csv(r"C:\Users\Abdullah\Desktop\Logic Veda\project\VUVL_dockets_2025_11.csv")
print(df.head(5))
print(df.columns.tolist())
print("Total rows:", len(df))
