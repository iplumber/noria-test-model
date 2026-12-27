"""Deterministic 2D point/single-part line Shapefiles. No GDAL installation required."""
from math import cos, degrees, sin, sqrt, tan
from struct import pack, unpack_from

WGS = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
       'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]')
PRJ = {4326: WGS+',AUTHORITY["EPSG","4326"]]',
       32644: 'PROJCS["WGS 84 / UTM zone 44N",'+WGS+'],PROJECTION["Transverse_Mercator"],'
              'PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",81],'
              'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",500000],'
              'PARAMETER["false_northing",0],UNIT["metre",1],AUTHORITY["EPSG","32644"]]'}


def lonlat(x, y):
    """Inverse UTM, WGS84 zone 44N. Snyder series for this local fixture only."""
    a, f, k = 6378137., 1/298.257223563, .9996
    e = f*(2-f)
    mu = y/k/(a*(1-e/4-3*e**2/64-5*e**3/256))
    n = f/(2-f)
    p = (mu+(1.5*n-27*n**3/32)*sin(2*mu)+(21*n**2/16-55*n**4/32)*sin(4*mu)
         +151*n**3/96*sin(6*mu)+1097*n**4/512*sin(8*mu))
    u, t = e/(1-e), tan(p)**2
    c = u*cos(p)**2
    d = (x-500000)/k*sqrt(1-e*sin(p)**2)/a
    lat = p-(1+c)*tan(p)*(d*d/2-(5+3*t+10*c-4*c*c-9*u)*d**4/24
                            +(61+90*t+298*c+45*t*t-252*u-3*c*c)*d**6/720)
    lon = (d-(1+2*t+c)*d**3/6+(5-2*c+28*t-3*c*c+8*u+24*t*t)*d**5/120)/cos(p)
    return round(81+degrees(lon), 10), round(degrees(lat), 10)


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def bbox(points):
    x, y = zip(*points)
    return min(x), min(y), max(x), max(y)


def geometry(paths):
    code = 1 if len(paths[0]) == 1 else 3
    box = bbox(pt for line in paths for pt in line)
    shp, shx = bytearray(), bytearray()
    for i, path in enumerate(paths, 1):
        check((len(path) == 1) == (code == 1) and path, "Geometry type")
        content = pack("<i", code)
        if code == 3:
            content += pack("<4d3i", *bbox(path), 1, len(path), 0)
        content += b"".join(pack("<dd", *p) for p in path)
        words = len(content)//2
        shx += pack(">ii", 50+len(shp)//2, words)
        shp += pack(">ii", i, words)+content

    def wrap(body):
        return (pack(">7i", 9994, 0, 0, 0, 0, 0, 50+len(body)//2)
                + pack("<ii8d", 1000, code, *box, 0, 0, 0, 0) + body)
    return wrap(shp), wrap(shx)


def check_index(shp, shx, count):
    """The desktop parser walks SHP sequentially and does not consult SHX."""
    for blob in (shp, shx):
        check(unpack_from(">i", blob, 24)[0]*2 == len(blob), "File length")
    check(shx[28:100] == shp[28:100] and len(shx) == 100+8*count, "Index header")
    pos = 100
    for i in range(count):
        offset, length = unpack_from(">ii", shx, 100+i*8)
        check(offset*2 == pos and unpack_from(">ii", shp, pos) == (i+1, length), f"SHX record {i+1}")
        pos += 8+length*2
    check(pos == len(shp), "Index tail")


# Positive integer: UTF-8 byte capacity; (width, decimal places): numeric.
COMMON = dict(ID=31)
EDGE = dict(**COMMON, NODE1=31, NODE2=31)
SCHEMA = {
    "junction": dict(**COMMON, ELEV=(11, 3), DEMAND=(18, 12), PATTERN=12, SITE=48, EMITTER=(18, 12)),
    "reservoir": dict(**COMMON, HEAD=(10, 3)),
    "tank": dict(**COMMON, BOTTOM=(10, 3), INIT=(14, 8), MINLVL=(8, 3), MAXLVL=(8, 3),
                 DIAM=(9, 3), MINVOL=(10, 3)),
    "pipe": dict(**EDGE, LENGTH=(12, 3), DIAM=(10, 3), ROUGH=(8, 3), LOSS=(8, 4), STATUS=8,
                 DN_MM=(6, 0), MATERIAL=12, LAID_YEAR=(4, 0)),
    "pump": dict(**EDGE, CURVE=12, PATTERN=12),
    "valve": dict(**EDGE, DIAM=(10, 3), TYPE=6, SETTING=(10, 4), LOSS=(8, 4)),
}


def dbf(schema, rows):
    cols = []
    for key, spec in schema.items():
        check(len(key) <= 10 and key.isascii(), key)
        cols.append((key, "C", spec, 0) if isinstance(spec, int) else (key, "N", *spec))
    size = 1+sum(c[2] for c in cols)
    # Fixed date for reproducible archives, not a date of survey.
    data = bytearray(pack("<4BIHH20x", 3, 126, 12, 16, len(rows), 33+32*len(cols), size))
    for key, kind, width, dec in cols:
        data += pack("<11sc4xBB14x", key.encode(), kind.encode(), width, dec)
    data += b"\r"
    for r in rows:
        data += b" "
        for key, kind, width, dec in cols:
            text = r[key]
            if kind == "N" and text:
                formatted = f"{float(text):.{dec}f}"
                check(float(formatted) == float(text), f"Precision loss: {text}")
                text = formatted
            raw = text.encode("utf-8")
            check(len(raw) <= width, f"Overflow: {key}={text}")
            data += raw.ljust(width) if kind == "C" else raw.rjust(width)
    return bytes(data)+b"\x1a"


def encode(layer, features, crs, bad_diameter=False):
    paths = [r["path"] for r in features]
    if crs == 4326:
        paths = [[lonlat(*p) for p in path] for path in paths]
    shp, shx = geometry(paths)
    check_index(shp, shx, len(features))
    schema = SCHEMA[layer].copy()
    if bad_diameter:
        schema["DIAM"] = 12
    return {"shp": shp, "shx": shx, "dbf": dbf(schema, features),
            "prj": PRJ[crs].encode(), "cpg": b"UTF-8\n"}
