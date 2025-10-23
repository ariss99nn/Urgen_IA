import os
import datetime
from flask import Flask, request, jsonify, render_template, g, url_for
import plotly.express as px
import plotly.io as pio

# Importar servicios
from services.logic_service import PredictionService 
from services.db_service import get_db, init_db, close_db

# --- CONFIGURACIÓN DE LA APLICACIÓN ---
app = Flask(__name__, instance_relative_config=True)

# Crea la carpeta 'instance' si no existe (Necesario para SQLite)
try:
    os.makedirs(app.instance_path)
except OSError:
    pass

# Inicializar y poblar la DB con el CSV (Solo si está vacía)
init_db(app)

# Crear una instancia del servicio de predicción de IA
prediction_service = PredictionService()

# --- HOOKS DE PETICIÓN (Request Hooks) ---
# Asegura que la conexión a la DB se abra antes de cada petición
@app.before_request
def before_request():
    g.db = get_db()

# Asegura que la conexión a la DB se cierre después de cada petición
@app.teardown_request
def teardown_request(exception):
    db = getattr(g, 'db', None)
    if db is not None:
        db.close()

# --- Funciones Auxiliares ---

def generate_folio_id(urgencia):
    """
    Genera un Folio ID único basado en la fecha y el ID secuencial de la tabla.
    Ejemplo: PR-2025-0063
    """
    prefix = 'PR' # Prefijo de Reporte
    year = datetime.datetime.now().strftime("%Y")
    
    # Obtener el número secuencial más alto de la base de datos
    # Usamos MAX(id) para obtener el último ID insertado y sumarle 1
    cursor = g.db.execute("SELECT MAX(id) FROM problematica_reportada")
    next_id = (cursor.fetchone()[0] or 0) + 1 
    
    return f"{prefix}-{year}-{next_id:04d}" 

def create_urgency_distribution_chart(predicted_urgency):
    """
    Genera un gráfico de distribución de urgencia de los datos históricos 
    usando Plotly y devuelve su representación HTML.
    """
    db = g.db
    # Obtener todos los registros de la DB para el gráfico histórico
    reports = db.execute("SELECT nivel_urgencia FROM problematica_reportada").fetchall()
    
    # Convertir a DataFrame para Plotly
    df = px.pd.DataFrame([dict(nivel_urgencia=r['nivel_urgencia']) for r in reports])
    
    # Calcular la frecuencia de cada nivel de urgencia
    urgency_counts = df['nivel_urgencia'].value_counts().reset_index()
    urgency_counts.columns = ['Nivel de Urgencia', 'Cantidad de Reportes']
    
    # Definir el orden y los colores para la visualización
    category_order = ['muy urgente', 'urgente', 'no tan urgente', 'no urgente']
    color_map = {
        'muy urgente': '#dc3545',     # Rojo
        'urgente': '#ffc107',         # Amarillo/Naranja
        'no tan urgente': '#28a745',  # Verde
        'no urgente': '#6c757d'       # Gris
    }
    
    # Crear el gráfico de barras con Plotly
    fig = px.bar(
        urgency_counts,
        x='Nivel de Urgencia',
        y='Cantidad de Reportes',
        title='Distribución Histórica de Niveles de Urgencia',
        category_orders={"Nivel de Urgencia": category_order},
        color='Nivel de Urgencia',
        color_discrete_map=color_map,
        text_auto=True # Muestra el valor en la barra
    )
    
    # Resaltar la predicción actual si está presente en el gráfico
    fig.for_each_trace(lambda t: t.update(marker_color='#007bff') if t.name == predicted_urgency else ())

    fig.update_layout(
        xaxis_title="Nivel de Urgencia",
        yaxis_title="Cantidad de Reportes (Historial)",
        showlegend=False,
        margin=dict(l=20, r=20, t=50, b=20),
        plot_bgcolor='rgba(0,0,0,0)', # Fondo transparente
        paper_bgcolor='rgba(0,0,0,0)',
    )
    
    # Convertir la figura a un div HTML (Plotly lo genera con su JS embebido)
    return pio.to_html(fig, full_html=False, include_plotlyjs=True)

# --- RUTAS DE LA APLICACIÓN ---

@app.route('/')
def index():
    """Ruta principal que sirve la interfaz de usuario."""
    return render_template('index.html')

@app.route('/api/predict', methods=['POST'])
def predict():
    """
    Ruta que recibe el comentario del usuario, ejecuta los modelos de IA,
    guarda el resultado en la DB y devuelve la predicción junto con el gráfico.
    """
    data = request.get_json()
    comentario = data.get('comentario')

    if not comentario:
        return jsonify({"error": "El campo 'comentario' es obligatorio."}), 400

    try:
        # 1. Generar predicciones usando el servicio de IA
        results = prediction_service.generate_response(comentario)
        urgencia_predicha = results['nivel_urgencia']
        
        # 2. GENERAR FOLIO ID antes de guardar (Usa la conexión global g.db)
        folio_id = generate_folio_id(urgencia_predicha)

        # 3. Guardar el nuevo reporte del usuario en la base de datos
        db = g.db
        db.execute(
            """INSERT INTO problematica_reportada 
               (folio_id, comentario, nivel_urgencia, categoria_problema, tiempo_de_accion, recomendacion, estado) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (folio_id, comentario, urgencia_predicha, results['categoria_problema'], results['tiempo_accion'], results['recomendacion'], 'Abierto')
        )
        db.commit() 
        
        # 4. Generar el gráfico de Plotly con el historial actualizado
        plotly_div = create_urgency_distribution_chart(urgencia_predicha)

        # 5. Devolver la respuesta al frontend
        response = {
            "status": "success",
            "folio_id": folio_id,
            "predicciones": results,
            "plotly_graph_div": plotly_div
        }
        
        return jsonify(response), 200

    except Exception as e:
        print(f"Error en la predicción o DB: {e}")
        # En caso de error, devuelve un resultado dummy y el error para debugging
        dummy_results = {
            'categoria_problema': 'ERROR DUMMY',
            'nivel_urgencia': 'no urgente',
            'tiempo_accion': 'largo plazo',
            'recomendacion': f"Error interno: {str(e)}"
        }
        return jsonify({
            "error": "Error interno del servidor al procesar la predicción.",
            "details": str(e)
        }), 500

if __name__ == '__main__':
    app.run(debug=True)
