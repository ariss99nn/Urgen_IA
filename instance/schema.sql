-- instance/schema.sql (Versión 2.0 - Añade Folio y Estado)

DROP TABLE IF EXISTS problematica_reportada;
DROP TABLE IF EXISTS recomendaciones; 

---------------------------------------------------
-- TABLA PRINCIPAL DE REPORTES Y PREDICCIONES
---------------------------------------------------
CREATE TABLE problematica_reportada (
    -- ID generado automáticamente por la base de datos
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- NUEVOS CAMPOS PARA SEGUIMIENTO DE TÍQUETES
    folio_id TEXT UNIQUE, -- Identificador único y legible (ej: PR-2025-001)
    estado TEXT NOT NULL DEFAULT 'Abierto', -- Estado inicial del reporte
    
    -- Campos del dataset original
    ciudad TEXT,
    comentario TEXT NOT NULL,
    
    -- Campos de la Predicción de IA
    categoria_problema TEXT,
    nivel_urgencia TEXT,
    tiempo_de_accion TEXT,
    recomendacion TEXT,
    
    -- Campos de fecha y metadata
    fecha_reporte TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    acceso_internet INTEGER,
    atencion_previa_gobierno INTEGER,
    zona TEXT 
);

---------------------------------------------------
-- TABLA DE RECOMENDACIONES (Se mantiene)
---------------------------------------------------
CREATE TABLE recomendaciones (
    categoria_problema TEXT PRIMARY KEY,
    descripcion_accion TEXT NOT NULL
);

INSERT INTO recomendaciones (categoria_problema, descripcion_accion) VALUES
('salud', 'Priorizar la atención médica. Enviar brigada de soporte y suministros.'),
('seguridad', 'Coordinar patrullajes y atención policial/bomberos urgente.'),
('educacion', 'Evaluar la infraestructura escolar y programar reparaciones prioritarias.'),
('medio ambiente', 'Iniciar limpieza y control ambiental y planificar la acción correctiva.');