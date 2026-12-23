# Historical Annual Returns (Real, Inflation-Adjusted)
# S&P 500 Total Return and 10-Year Treasury Bonds
# Source: Public historical market data (NYU Stern / Damodaran, Robert Shiller)
# All returns are REAL (after inflation): (1 + nominal) / (1 + CPI) - 1.
# 2024-2025 from Damodaran's January 2026 update (S&P 500 with dividends
# +24.88%/+17.72%, 10-year Treasury -1.64%/+7.80%) deflated by Dec-to-Dec
# CPI-U (+2.89%/+2.74%). Earlier years as previously compiled.

HISTORICAL_RETURNS = {
    # Year: (Stock Real Return, Bond Real Return)
    1926: (0.0766, 0.0464),
    1927: (0.3549, 0.0614),
    1928: (0.3988, 0.0298),
    1929: (-0.1466, 0.0694),
    1930: (-0.2590, 0.1115),
    1931: (-0.3853, 0.0012),
    1932: (-0.1419, 0.1876),
    1933: (0.5765, 0.0189),
    1934: (0.0144, 0.0878),
    1935: (0.4461, 0.0331),
    1936: (0.3255, 0.0590),
    1937: (-0.3824, -0.0271),
    1938: (0.2925, 0.0809),
    1939: (0.0041, 0.0580),
    1940: (-0.0978, 0.0903),
    1941: (-0.1777, -0.0578),
    1942: (0.1192, -0.0696),
    1943: (0.2281, 0.0022),
    1944: (0.1736, 0.0054),
    1945: (0.3444, 0.0780),
    1946: (-0.2612, -0.1340),
    1947: (-0.0254, -0.0968),
    1948: (-0.0065, 0.0103),
    1949: (0.1979, 0.0909),
    1950: (0.2506, -0.0466),
    1951: (0.1607, -0.0622),
    1952: (0.1178, 0.0121),
    1953: (-0.0162, 0.0265),
    1954: (0.5256, 0.0578),
    1955: (0.3129, -0.0036),
    1956: (0.0356, -0.0477),
    1957: (-0.1378, 0.0407),
    1958: (0.4172, -0.0381),
    1959: (0.1032, -0.0313),
    1960: (-0.0129, 0.1228),
    1961: (0.2564, 0.0138),
    1962: (-0.1000, 0.0517),
    1963: (0.2063, 0.0030),
    1964: (0.1548, 0.0248),
    1965: (0.1045, -0.0091),
    1966: (-0.1328, 0.0171),
    1967: (0.2009, -0.0489),
    1968: (0.0650, -0.0295),
    1969: (-0.1431, -0.0728),
    1970: (0.0001, 0.0603),
    1971: (0.1063, 0.0924),
    1972: (0.1557, 0.0212),
    1973: (-0.2337, -0.0760),
    1974: (-0.3749, -0.0826),
    1975: (0.3015, 0.0123),
    1976: (0.1878, 0.1111),
    1977: (-0.1153, -0.0370),
    1978: (-0.0134, -0.0692),
    1979: (0.0586, -0.0993),
    1980: (0.1932, -0.0994),
    1981: (-0.1469, 0.0370),
    1982: (0.1736, 0.3629),
    1983: (0.1897, 0.0025),
    1984: (0.0227, 0.1108),
    1985: (0.2633, 0.2540),
    1986: (0.1462, 0.2244),
    1987: (0.0203, -0.0477),
    1988: (0.1216, 0.0403),
    1989: (0.2700, 0.1301),
    1990: (-0.0910, 0.0303),
    1991: (0.2631, 0.1556),
    1992: (0.0446, 0.0437),
    1993: (0.0706, 0.1264),
    1994: (-0.0154, -0.0533),
    1995: (0.3400, 0.2095),
    1996: (0.1989, -0.0167),
    1997: (0.3134, 0.1196),
    1998: (0.2700, 0.1326),
    1999: (0.1753, -0.0645),
    2000: (-0.1214, 0.1398),
    2001: (-0.1311, 0.0525),
    2002: (-0.2370, 0.1493),
    2003: (0.2625, 0.0036),
    2004: (0.0769, 0.0151),
    2005: (0.0149, -0.0045),
    2006: (0.1324, 0.0053),
    2007: (0.0130, 0.0628),
    2008: (-0.3655, 0.2041),
    2009: (0.2345, -0.1139),
    2010: (0.1278, 0.0691),
    2011: (-0.0004, 0.1389),
    2012: (0.1341, 0.0229),
    2013: (0.2994, -0.0762),
    2014: (0.1369, 0.1027),
    2015: (0.0073, 0.0081),
    2016: (0.0954, 0.0036),
    2017: (0.1942, 0.0021),
    2018: (-0.0624, -0.0194),
    2019: (0.2904, 0.0648),
    2020: (0.1612, 0.0977),
    2021: (0.2159, -0.0413),
    2022: (-0.2512, -0.1751),
    2023: (0.2192, -0.0014),
    2024: (0.2137, -0.0440),
    2025: (0.1458, 0.0493),
}

# Convert to list for random sampling
YEARS = sorted(HISTORICAL_RETURNS.keys())
STOCK_RETURNS = [HISTORICAL_RETURNS[y][0] for y in YEARS]
BOND_RETURNS = [HISTORICAL_RETURNS[y][1] for y in YEARS]


def get_statistics():
    """Calculate and return statistics for historical returns."""
    import numpy as np
    return {
        'years': len(YEARS),
        'year_range': (YEARS[0], YEARS[-1]),
        'stock_mean': np.mean(STOCK_RETURNS),
        'stock_std': np.std(STOCK_RETURNS),
        'stock_min': min(STOCK_RETURNS),
        'stock_min_year': YEARS[STOCK_RETURNS.index(min(STOCK_RETURNS))],
        'stock_max': max(STOCK_RETURNS),
        'stock_max_year': YEARS[STOCK_RETURNS.index(max(STOCK_RETURNS))],
        'bond_mean': np.mean(BOND_RETURNS),
        'bond_std': np.std(BOND_RETURNS),
    }


if __name__ == "__main__":
    import numpy as np
    stats = get_statistics()
    print(f"Historical data: {stats['years']} years ({stats['year_range'][0]}-{stats['year_range'][1]})")
    print(f"\nStock returns (real):")
    print(f"  Mean: {stats['stock_mean']:.2%}")
    print(f"  Std:  {stats['stock_std']:.2%}")
    print(f"  Min:  {stats['stock_min']:.2%} ({stats['stock_min_year']})")
    print(f"  Max:  {stats['stock_max']:.2%} ({stats['stock_max_year']})")
    print(f"\nBond returns (real):")
    print(f"  Mean: {stats['bond_mean']:.2%}")
    print(f"  Std:  {stats['bond_std']:.2%}")
