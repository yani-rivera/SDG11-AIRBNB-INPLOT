import pandas as pd
d = 'data/input/TGU/'
read = lambda f: pd.read_csv(d + f, encoding='utf-8-sig', dtype={'uid': str, 'month': str})
p = read('prices.csv'); i = p.columns[0]
p = p[(p['type'] == 'Apartment') & p['price'].notna()].sort_values('month')
p['uid'] = p['uid'].mask(p['uid'] == 'NO_UID')  # the latest month that has a neighborhood decides, as in the posters
b = read('cards.csv').groupby('listing_id')['bedrooms'].median()
t = p.groupby(i).agg(price=('price', 'median'), uid=('uid', 'last'))
t['bedrooms'] = t.index.map(b)
n = read('neighborhoods.csv').drop_duplicates('SDG11UID').set_index('SDG11UID')['neighborhood']
t['name'] = t['uid'].map(n).str.split(' | ', regex=False).str[0]
top = t['name'].value_counts().head(10).index
g = t[t['name'].isin(top)].groupby('name')
r = pd.DataFrame({'n': g.size(), 'price': g['price'].median(), 'mean_bedrooms': g['bedrooms'].mean().round(2), 'unknown': g['bedrooms'].apply(lambda s: s.isna().sum())})
for k in (1, 2, 3):
    q = t[(t['bedrooms'] == k) & t['name'].isin(top)].groupby('name')['price']
    r[f'n{k}'] = q.size(); r[f'price{k}'] = q.median()
print(r.sort_values('n', ascending=False).round(1).to_string())
