import sqlite3
import pandas as pd
import os
from flask import current_app, g # Importamos 'g' para el manejo de la DB en el contexto de Flask

# La base de datos se creará en la carpeta 'instance'
DATABASE = 'asistente_civico.sqlite' 
# El CSV debe estar en la raíz del proyecto, junto a app.py
CSV_PATH = 'dataset_class.csv' 

def get_db():
    """Establece la conexión a la base de datos. Crea el archivo .sqlite si no existe."""
    # Usamos current_app.instance_path para ubicar la DB en la carpeta 'instance/'
    db_path = os.path.join(current_app.instance_path, DATABASE)
    db = sqlite3.connect(
        db_path,
        detect_types=sqlite3.PARSE_DECLTYPES
    )
    db.row_factory = sqlite3.Row
    return db

def close_db(e=None):
    """Cierra la conexión a la base de datos si está abierta."""
    # Usa getattr para obtener la conexión almacenada en el contexto global de la solicitud (g)
    db = getattr(g, 'db', None)
    if db is not None:
        db.close()

def init_db(app):
    """Crea la estructura de la DB y migra el CSV."""
    with app.app_context():
        db = get_db()
        
        # 1. Ejecutar el schema.sql para crear tablas
        schema_path = os.path.join(app.root_path, 'instance', 'schema.sql')
        if not os.path.exists(schema_path):
             print(f"ERROR: No se encontró schema.sql en {schema_path}. ¡La DB no puede crearse!")
             return

        with open(schema_path, 'r') as f:
            db.executescript(f.read())
        
        # 2. Migrar datos del CSV si la tabla está vacía
        try:
            cursor = db.execute("SELECT COUNT(*) FROM problematica_reportada")
            if cursor.fetchone()[0] == 0:
                print("Iniciando migración de dataset_class.csv a SQLite...")
                
                # Cargar el DataFrame desde la raíz del proyecto
                df = pd.read_csv(CSV_PATH)
                
                # Renombrar/Alinear columnas para schema.sql
                df = df.rename(columns={
                    'categoria_del_problema': 'categoria_problema',
                    'nivel_de_urgencia': 'nivel_urgencia',
                    'fecha_del_reporte': 'fecha_reporte',
                    'acceso_a_internet': 'acceso_internet',
                    'atencion_previa_del_gobierno': 'atencion_previa_gobierno',
                    'zona_rural': 'zona',
                    'tiempo_de_accion': 'tiempo_de_accion'
                })
                
                # Columnas a migrar (debe coincidir con schema.sql)
                cols = ['ciudad', 'comentario', 'categoria_problema', 'nivel_urgencia', 
                        'fecha_reporte', 'acceso_internet', 'atencion_previa_gobierno', 
                        'zona', 'recomendacion', 'tiempo_de_accion']
                
                df[cols].to_sql('problematica_reportada', db, if_exists='append', index=False)
                print(f"✅ Migración completada. {len(df)} registros insertados.")
            else:
                 print("La tabla problematica_reportada ya contiene datos. Migración omitida.")
                 
        except FileNotFoundError:
             print(f"ERROR: No se encontró el archivo CSV en {CSV_PATH}. Asegúrese que esté en la carpeta raíz.")
        except Exception as e:
            print(f"ERROR durante la migración del CSV: {e}")
            
        db.commit()