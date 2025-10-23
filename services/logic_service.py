import pickle
import os
import re
from unidecode import unidecode
from nltk.corpus import stopwords
import nltk
import numpy as np
import pandas as pd # Añadido para manejo de datos si es necesario

# --- IMPORTACIONES DE HUGGING FACE / TRANSFORMERS ---
# Se asume que el modelo fue entrenado en PyTorch
from transformers import AutoTokenizer, AutoModelForSequenceClassification 
import torch
# ----------------------------------------------------

# Descargar las stopwords de NLTK si no están presentes
try:
    stopwords.words('spanish')
except LookupError:
    nltk.download('stopwords')

# --- Rutas de Modelos ---
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', 'models')
URGENCIA_MODEL_PATH = os.path.join(MODEL_DIR, 'urgencia_pipeline_v3.pkl')

# RUTA PARA EL MODELO TRANSFORMER (Carpeta, no archivo .pkl)
CATEGORIA_MODEL_DIR = os.path.join(MODEL_DIR, 'categoria_model') 
LABEL_ENCODER_PATH = os.path.join(CATEGORIA_MODEL_DIR, 'label_encoder_classes.npy')

SPANISH_STOPWORDS = stopwords.words('spanish')

class PredictionService:
    def __init__(self):
        print("Cargando Modelos de IA (Sklearn y Transformer)...")
        # 1. Cargar el modelo SKLEARN de Urgencia (Sin cambios)
        self.urgencia_pipeline = self._load_model(URGENCIA_MODEL_PATH)
        
        # 2. Cargar el modelo TRANSFORMER de Categoría (¡NUEVO PROCESO!)
        self.categoria_tokenizer = None
        self.categoria_model = None
        self.categoria_labels = None
        self._load_transformer_model()

        if not self.urgencia_pipeline or not self.categoria_model:
            print("ADVERTENCIA: Falló la carga de modelos. La predicción usará valores DUMMY.")

    def _load_model(self, path):
        """Carga el modelo Sklearn/Pickle."""
        try:
            with open(path, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            print(f"Error al cargar SKLEARN {path}: {e}")
            return None

    def _load_transformer_model(self):
        """Carga el modelo y tokenizer de Hugging Face."""
        try:
            # Cargar Tokenizer y Modelo
            self.categoria_tokenizer = AutoTokenizer.from_pretrained(CATEGORIA_MODEL_DIR)
            self.categoria_model = AutoModelForSequenceClassification.from_pretrained(CATEGORIA_MODEL_DIR)
            self.categoria_model.eval() # Poner el modelo en modo evaluación

            # Cargar las etiquetas (clases) para decodificar la predicción numérica
            self.categoria_labels = np.load(LABEL_ENCODER_PATH, allow_pickle=True)
            print("✅ Modelo Transformer de Categoría cargado exitosamente.")
        except Exception as e:
            print(f"Error al cargar TRANSFORMER de Categoría en {CATEGORIA_MODEL_DIR}: {e}")

    def _preprocess(self, comentario):
        """Aplica la limpieza (Stopwords/acentos) para el modelo Sklearn."""
        if comentario is None:
            return [""]
        text = str(comentario).lower()
        text = unidecode(text)
        text = re.sub(r'[^a-z\s]', '', text) 
        
        tokens = text.split()
        tokens = [token for token in tokens if token not in SPANISH_STOPWORDS]
        
        return [" ".join(tokens)] # Retorna una lista de strings para Sklearn

    # --------------------------------------------------------
    # FUNCIONES DE PREDICCIÓN CON MODELO
    # --------------------------------------------------------

    def predict_urgencia(self, comentario):
        """Predice el nivel de urgencia (usa Sklearn)."""
        clean_text_list = self._preprocess(comentario)
        if self.urgencia_pipeline:
            return self.urgencia_pipeline.predict(clean_text_list)[0]
        return 'urgente (DUMMY)'

    def predict_categoria(self, comentario):
        """Predice la categoría (usa Transformer)."""
        if self.categoria_model and self.categoria_tokenizer and self.categoria_labels is not None:
            # 1. Tokenizar (usando el tokenizer de Hugging Face)
            inputs = self.categoria_tokenizer(
                comentario, 
                return_tensors="pt", 
                truncation=True, 
                padding=True
            )
            
            # 2. Inferencia
            with torch.no_grad():
                outputs = self.categoria_model(**inputs)

            # 3. Decodificar la predicción
            logits = outputs.logits
            predicted_class_id = torch.argmax(logits, dim=1).item()
            
            # Mapear el ID predicho al nombre de la clase
            return self.categoria_labels[predicted_class_id]
        
        return 'salud (DUMMY)' # Retorno Dummy si el modelo no carga
    
    # --------------------------------------------------------
    # LÓGICA DE NEGOCIO (El resto se mantiene igual)
    # --------------------------------------------------------

    def _map_urgencia_to_tiempo(self, urgencia):
        # ... (Tu función de mapeo) ...
        mapping = {
            'muy urgente': 'inmediato',
            'urgente': 'mediato',
            'no tan urgente': 'corto plazo',
            'no urgente': 'largo plazo'
        }
        return mapping.get(urgencia, 'A determinar')

    def _get_recomendacion(self, categoria, urgencia):
        # ... (Tu lógica de recomendación) ...
        base_recomendaciones = {
            'salud': "Priorizar la atención médica. Enviar brigada de soporte y suministros.",
            'seguridad': "Coordinar patrullajes y atención policial/bomberos urgente.",
            'educacion': "Evaluar la infraestructura escolar y programar reparaciones prioritarias.",
            'medio ambiente': "Iniciar limpieza y control ambiental. Coordinar recolección de residuos."
        }
        
        if urgencia == 'muy urgente':
            return f"ACCIÓN INMEDIATA REQUERIDA. {base_recomendaciones.get(categoria, 'Evaluar la acción correctiva.')}"
        
        return base_recomendaciones.get(categoria, 'Evaluar la acción correctiva.')

    def generate_response(self, comentario):
        # ... (Tu función de orquestación) ...
        
        categoria = self.predict_categoria(comentario)
        urgencia = self.predict_urgencia(comentario)
        
        tiempo_accion = self._map_urgencia_to_tiempo(urgencia)
        recomendacion = self._get_recomendacion(categoria, urgencia)
        
        return {
            'categoria_problema': categoria,
            'nivel_urgencia': urgencia,
            'tiempo_accion': tiempo_accion,
            'recomendacion': recomendacion
        }