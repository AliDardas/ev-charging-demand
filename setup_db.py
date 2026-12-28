"""One-time setup for an empty ev_project schema."""
from getpass import getpass
import pandas as pd
import oracledb

df = pd.read_csv("Ev_data.csv", sep=";", decimal=",", parse_dates=["plugin_time"]).drop_duplicates()
with oracledb.connect(user="ev_project", password=getpass("Oracle password: "), dsn="localhost:1521/XEPDB1") as connection:
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE daily_demand (
                location VARCHAR2(30) NOT NULL,
                demand_date DATE NOT NULL,
                demand NUMBER(10) NOT NULL,
                CONSTRAINT pk_daily_demand
                PRIMARY KEY (location, demand_date),
                CONSTRAINT chk_demand
                CHECK (demand >= 0)
            )
        """)

        print("Table created successfully!")

        db_data = (
            df.set_index("plugin_time")
            .groupby("location")
            .resample("D")
            .size()
            .reset_index(name="demand")
        )

        db_data.rename(columns={"plugin_time": "demand_date"}, inplace=True)

        print(db_data.head())
        print(db_data.shape)

        records = [
            (row.location, row.demand_date.to_pydatetime(), int(row.demand))
            for row in db_data.itertuples()
        ]

        cursor.executemany("""
            INSERT INTO daily_demand (location, demand_date, demand)
            VALUES (:1, :2, :3)
        """, records)

        connection.commit()

        print("Records inserted:", cursor.rowcount)

        cursor.execute("""
            SELECT COUNT(*) FROM daily_demand
        """)

        print("Total records:", cursor.fetchone()[0])

