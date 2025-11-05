import boto3
import pg8000
import pandas as pd
from io import StringIO
from datetime import datetime
import os
import json

# Clientes AWS
s3 = boto3.client('s3')
ssm = boto3.client('ssm')

def lambda_handler(event, context):
    # Variables de entorno
    RDS_HOST = os.environ['RDS_HOST']
    RDS_USER = os.environ['RDS_USER']
    RDS_PASS = os.environ['RDS_PASS']
    RDS_DB = os.environ['RDS_DB']
    BUCKET = os.environ['S3_BUCKET']

    # Definir carpetas dentro del bucket
    STAGING_PREFIX = "bronze/"
    EVIDENCIA_PREFIX = "evidencia/"

    # Tablas y columnas de control
    TABLES = {
        "orders": "order_purchase_timestamp",
        "order_items": "shipping_limit_date",
        "order_reviews": "review_creation_date",
        "order_payments": "payment_sequential",
        "customers": "customer_unique_id",
        "products": "product_id",
        "sellers": "seller_id"
    }

    # Conectarse a RDS
    conn = pg8000.connect(
        host=RDS_HOST,
        user=RDS_USER,
        password=RDS_PASS,
        database=RDS_DB,
        port=5432
    )

    evidencia = {}
    for table, col in TABLES.items():
        result = process_table(conn, table, col, BUCKET, STAGING_PREFIX)
        evidencia[table] = result

    conn.close()

    # Guardar log diario en la carpeta de evidencia
    log_name = EVIDENCIA_PREFIX + datetime.now().strftime("%Y-%m-%d-log.json")
    s3.put_object(
        Bucket=BUCKET,
        Key=log_name,
        Body=json.dumps(evidencia, indent=4)
    )

    print("Evidencia guardada:", evidencia)
    return {"status": "OK", "evidencia": evidencia}


def process_table(conn, table, col, bucket, prefix):
    PARAM_NAME = f"/{table}/last_value"

    # Definir la ruta del CSV directamente dentro de bronze/
    key = f"{prefix}{table}.csv"

    # Verificar si existe el CSV en S3
    try:
        s3.head_object(Bucket=bucket, Key=key)
        csv_exists = True
    except s3.exceptions.ClientError:
        csv_exists = False

    # Obtener último valor procesado
    if csv_exists:
        try:
            response = ssm.get_parameter(Name=PARAM_NAME)
            last_value = response['Parameter']['Value']
        except ssm.exceptions.ParameterNotFound:
            last_value = None
    else:
        # Si el CSV no existe, forzar recarga completa
        last_value = None

    # Construir query incremental con comillas si es texto o fecha
    if last_value:
        if "timestamp" in col or "date" in col:
            condition = f"WHERE {col} > '{last_value}'"
        else:
            if any(c.isalpha() for c in last_value):
                condition = f"WHERE {col} > '{last_value}'"
            else:
                condition = f"WHERE {col} > {last_value}"
    else:
        condition = ""

    order_by = f"ORDER BY {col} ASC"
    query = f"SELECT * FROM {table} {condition} {order_by}"

    # Ejecutar query
    cursor = conn.cursor()
    cursor.execute(query)
    columns = [desc[0] for desc in cursor.description]
    data = cursor.fetchall()
    df_new = pd.DataFrame(data, columns=columns)

    if df_new.empty:
        return "sin cambios"

    # Intentar leer el archivo actual en staging
    if csv_exists:
        try:
            obj = s3.get_object(Bucket=bucket, Key=key)
            df_existing = pd.read_csv(obj['Body'])
        except s3.exceptions.ClientError:
            df_existing = pd.DataFrame()
    else:
        df_existing = pd.DataFrame()

    # Combinar y eliminar duplicados
    df_combined = pd.concat([df_existing, df_new]).drop_duplicates().reset_index(drop=True)

    # Guardar CSV actualizado en staging
    csv_buffer = StringIO()
    df_combined.to_csv(csv_buffer, index=False)
    s3.put_object(Bucket=bucket, Key=key, Body=csv_buffer.getvalue())

    # Actualizar parámetro incremental
    new_value = str(df_new[col].max())
    ssm.put_parameter(Name=PARAM_NAME, Value=new_value, Type='String', Overwrite=True)

    return f"{len(df_new)} nuevos registros"
