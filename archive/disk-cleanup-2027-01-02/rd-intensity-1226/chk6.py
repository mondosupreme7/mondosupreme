import pandas as pd
M=pd.read_csv('data/cov_final.csv')
print(M.groupby('reb_year').agg(n=('label','size'),scored=('rev2','sum'),std=('std2','sum'),rd=('rd2','sum')).to_string())
