# Split files

Four intermediate tables from `event-ideas-1224/scratch/` were too large for a single push, so each is stored as consecutive parts split on line boundaries: `<name>.part1ofN`, `<name>.part2ofN`, and so on. Rejoin them in order to recover the original file byte for byte:

```
cat filings_all.csv.part*of* > filings_all.csv
```

| Original file | Parts | SHA-256 of the rejoined file |
| --- | --- | --- |
| `event-ideas-1224/scratch/filings_all.csv` | 5 | `4922f565432aa411e46281e18865b15d3d4d680e4b13cb846d8adf5b60a7535d` |
| `event-ideas-1224/scratch/filings_members.csv` | 4 | `3535ce043f5a72bbeb284696fa212ce99ab057456023f46b5d21434d158eedb6` |
| `event-ideas-1224/scratch/lp_pairs.csv` | 4 | `49576ba3480e17d5a9b3f2264e6a94158d45b7334001577262349c71bae252e1` |
| `event-ideas-1224/scratch/lp_sims.csv` | 3 | `24e278e5fbd68f131077279658a5a7d9b3a2aa13c3eaf2d658930669566dd9e5` |
