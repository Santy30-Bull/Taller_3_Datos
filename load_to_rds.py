# load_to_rds_sampled.py
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

# CONFIG
SQLITE_FILE = "olist.sqlite"
DB_URI = "Quite esta parte porque aqui estaban mis credenciales del RDS"

# Conexiones
sqlite_conn_str = f"sqlite:///{SQLITE_FILE}"
engine_sqlite = create_engine(sqlite_conn_str)
engine_rds = create_engine(DB_URI, connect_args={"sslmode": "require"}, pool_pre_ping=True)

tables = [
    "customers",
    "geolocation",
    "order_items",
    "order_payments",
    "order_reviews",
    "orders",
    "product_category_name_translation",
    "products",
    "sellers"
]

def load_table_sampled(table_name, sample_frac=0.05):
    print(f"📦 Cargando el {sample_frac*100:.0f}% de: {table_name}")
    try:
        # Contamos las filas totales
        total_rows = pd.read_sql_query(f"SELECT COUNT(*) as n FROM \"{table_name}\"", con=engine_sqlite).iloc[0, 0]
        sample_size = max(1, int(total_rows * sample_frac))

        print(f"Total filas: {total_rows} → tomando muestra de {sample_size} filas")

        # Seleccionamos una muestra aleatoria directamente desde SQLite
        sql = f"SELECT * FROM \"{table_name}\" ORDER BY RANDOM() LIMIT {sample_size}"
        df_sample = pd.read_sql_query(sql, con=engine_sqlite)

        # Subimos la muestra al RDS (reemplazando cualquier tabla anterior)
        df_sample.to_sql(name=table_name, con=engine_rds, if_exists='replace', index=False, method='multi', chunksize=1000)

        print(f"✅ {table_name}: muestra cargada correctamente ({len(df_sample)} filas).")

    except SQLAlchemyError as e:
        print(f"❌ Error SQLAlchemy al cargar {table_name}: {e}")
        raise
    except Exception as e:
        print(f"❌ Error inesperado al cargar {table_name}: {e}")
        raise

def main():
    for t in tables:
        load_table_sampled(t)
    print("🎉 Todas las tablas cargadas con una muestra del 5%.")

if __name__ == "__main__":
    main()
