"""Un motor, una operación y un proceso por muestra del perfil C."""
import json
import os
from pathlib import Path
import sys
import time

from fixtures import COLUMNS, require
from oracle import numeric

ENGINE, CASE, DIRECTORY, TARGET, THREADS, MODE = sys.argv[1:]
THREADS = int(THREADS)
TARGET = Path(TARGET)
require(len(os.sched_getaffinity(0)) == THREADS, "Afinidad")
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
             "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS", "POLARS_MAX_THREADS"):
    require(os.environ.get(name) == str(THREADS), name)
import numpy as np

FILES = [str(Path(DIRECTORY) / f"shard{i:03d}.csv") for i in range(64)]
COLUMNS_NEEDED = dict(C1=COLUMNS, C2=["product", "amount", "status"], C3=["id", "amount"],
                      C4=["id", "amount"])[CASE]


def write(result):
    if CASE == "C1":
        TARGET.write_bytes(numeric(result))
    elif CASE == "C2":
        with TARGET.open("wb") as stream:
            stream.writelines(map(numeric, result))
    else:
        raw = memoryview(np.ascontiguousarray(result, dtype="<i8")).cast("B")
        with TARGET.open("wb", buffering=0) as stream:
            for at in range(0, len(raw), 65536):
                chunk = raw[at:at + 65536]
                require(stream.write(chunk) == len(chunk), "Escritura incompleta")


def polars():
    import polars as pl
    require(pl.__version__ == "2.2.0" and pl.thread_pool_size() == THREADS, "Polars")
    schema = dict(zip(COLUMNS, [pl.Int64]*7 + [pl.String]*3))

    def execute():
        data = pl.scan_csv(FILES, schema=schema)
        if CASE == "C1":
            query = data.select(pl.len(), pl.col(COLUMNS[:7]).sum(),
                                pl.col(COLUMNS[7:]).str.len_bytes().cast(pl.Int64).sum())
        elif CASE == "C2":
            amount = pl.col("amount")
            query = (data.filter((pl.col("status") == 1) & (amount >= 0)).group_by("product")
                     .agg(pl.len().alias("n"), amount.count().alias("valid"), amount.sum().alias("sum"),
                          amount.min().alias("min"), amount.max().alias("max"))
                     .sort(["sum", "n", "product"], descending=[True, True, False]))
        else:
            query = (data.select("id", "amount").sort(["amount", "id"], descending=[True, False])
                     .select("id"))
            if CASE == "C4":
                query = query.head(100)
        if MODE == "plan":
            dot = query.show_graph(plan_stage="physical", engine="streaming", raw_output=True)
            TARGET.write_text(dot.replace(DIRECTORY, "shards"))
            return
        result = query.collect(engine="streaming")
        if CASE == "C1":
            write(result.row(0))
        elif CASE == "C2":
            write(result.iter_rows())
        else:
            write(result["id"].to_numpy())

    return execute, pl.__version__


def duckdb():
    import duckdb as db
    require(db.__version__ == "2.0.1", "DuckDB")
    tmp = str(TARGET.parent / "duck-tmp")
    con = db.connect(config={"threads": THREADS, "temp_directory": tmp})
    require(int(con.sql("select current_setting('threads')").fetchall()[0][0]) == THREADS, "DuckDB threads")
    columns = dict(zip(COLUMNS, ["BIGINT"]*7+["VARCHAR"]*3))
    glob = str(Path(DIRECTORY) / "shard*.csv").replace("'", "''")
    scan = f"""read_csv('{glob}',header=true,auto_detect=false,columns={columns},delim=',',quote='"',escape='"')"""
    if CASE == "C1":
        expr = [f"sum({n})" for n in COLUMNS[:7]] + [f"sum(strlen({n}))" for n in COLUMNS[7:]]
        sql = f"select count(*),{','.join(expr)} from {scan}"
    elif CASE == "C2":
        sql = ("select product,count(*),count(amount),sum(amount),min(amount),max(amount) "
               f"from {scan} where status=1 and amount>=0 group by product order by 4 desc,2 desc,1 asc")
    else:
        sql = f"select id from {scan} order by amount desc,id asc" + (" limit 100" if CASE == "C4" else "")
    TARGET.with_suffix(".duck.json").unlink(missing_ok=True)
    profile = str(TARGET.with_suffix(".duck.json")).replace("'", "''")
    con.execute("SET enable_profiling='json'")
    con.execute(f"SET profiling_output='{profile}'")

    def execute():
        result = con.sql(sql)
        if CASE == "C1":
            write(result.fetchall()[0])
        elif CASE == "C2":
            write(result.fetchall())
        else:
            write(result.fetchnumpy()["id"])

    return execute, db.__version__


def arrow():
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as pcsv
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    require(pa.__version__ == "27.0.0" and pa.cpu_count() == pa.io_thread_count() == THREADS == 1, "Arrow")
    types = dict(zip(COLUMNS, [pa.int64()]*7+[pa.string()]*3))
    options = dict(read_options=pcsv.ReadOptions(use_threads=False),
                   parse_options=pcsv.ParseOptions(newlines_in_values=True),
                   convert_options=pcsv.ConvertOptions(column_types=types, include_columns=COLUMNS_NEEDED))
    order = [("amount", "descending"), ("id", "ascending")]

    def execute():
        sums, parts = [0]*11, []
        for path in FILES:
            with pcsv.open_csv(path, **options) as source:
                for batch in source:
                    if CASE == "C1":
                        sums[0] += batch.num_rows
                        for i, col in enumerate(batch.columns):
                            sums[i+1] += pc.sum(col if i < 7 else pc.binary_length(col)).as_py()
                        continue
                    table = pa.Table.from_batches([batch])
                    if CASE == "C2":
                        keep = pc.and_(pc.equal(batch["status"], 1), pc.greater_equal(batch["amount"], 0))
                        measures = [("amount", f) for f in ("count", "sum", "min", "max")]
                        parts.append(table.filter(keep).group_by("product", use_threads=False).aggregate(measures))
                    elif CASE == "C3":
                        parts.append(table)
                    else:
                        parts.append(table.sort_by(order).slice(0, 100))
        if CASE == "C1":
            write(sums)
        elif CASE == "C2":
            result = (pa.concat_tables(parts).group_by("product", use_threads=False)
                      .aggregate([("amount_count", "sum"), ("amount_sum", "sum"),
                                  ("amount_min", "min"), ("amount_max", "max")])
                      .sort_by([("amount_sum_sum", "descending"), ("amount_count_sum", "descending"),
                                ("product", "ascending")]))
            # El perfil C excluye nulos. count y valid_count coinciden.
            write((p, n, n, s, lo, hi) for p, n, s, lo, hi in zip(*(v.to_pylist() for v in result.columns)))
        else:
            result = pa.concat_tables(parts).sort_by(order)
            if CASE == "C4":
                result = result.slice(0, 100)
            write(result["id"].to_numpy())

    return execute, pa.__version__


def pandas():
    import pandas as pd
    require(pd.__version__ == "2.2.3" and THREADS == 1, "pandas")
    dtype = dict(zip(COLUMNS, ["int64"]*7+["string"]*3))
    options = dict(usecols=COLUMNS_NEEDED, dtype=dtype, engine="c", chunksize=50000, keep_default_na=False)
    order = dict(by=["amount", "id"], ascending=[False, True])

    def execute():
        sums, parts = np.zeros(11, dtype="int64"), []
        for path in FILES:
            with pd.read_csv(path, **options) as stream:
                for data in stream:
                    if CASE == "C1":
                        sums[0] += len(data)
                        sums[1:8] += data[COLUMNS[:7]].sum().values
                        for i, name in enumerate(COLUMNS[7:]):
                            sums[i+8] += int(data[name].str.encode("utf-8").str.len().sum())
                    elif CASE == "C2":
                        filtered = data[(data.status == 1) & (data.amount >= 0)]
                        group = filtered.groupby("product", dropna=False, sort=False)
                        parts.append(group.amount.agg(["size", "count", "sum", "min", "max"]).reset_index())
                    elif CASE == "C3":
                        parts.append(data)
                    else:
                        parts.append(data.sort_values(**order).head(100).copy())
        if CASE == "C1":
            write(sums)
        elif CASE == "C2":
            result = (pd.concat(parts).groupby("product", dropna=False, sort=False)
                      .agg(dict(size="sum", count="sum", sum="sum", min="min", max="max")).reset_index()
                      .sort_values(["sum", "size", "product"], ascending=[False, False, True]))
            write(result.itertuples(index=False, name=None))
        else:
            result = pd.concat(parts).sort_values(**order)
            if CASE == "C4":
                result = result.head(100)
            write(result.id.values)

    return execute, pd.__version__


operation, version = {"polars": polars, "duckdb": duckdb, "arrow": arrow, "pandas": pandas}[ENGINE]()
start = time.monotonic_ns()
operation()
info = dict(ns=time.monotonic_ns()-start, workers=THREADS, version=version, numpy=np.__version__)
if ENGINE == "duckdb":
    profile = json.loads(TARGET.with_suffix(".duck.json").read_text())
    info.update(temp_bytes=profile["system"]["peak_temp_dir_size"], spilled_bytes=profile["system"]["total_bytes_spilled"],
                buffer_bytes=profile["system"]["peak_buffer_memory"])
print(json.dumps(info))
