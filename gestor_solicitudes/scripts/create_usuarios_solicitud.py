"""
Creates the usuarios_solicitud table if it doesn't exist.
Run once from the project root.
"""
import sys
sys.path.insert(0, 'c:\\dev\\gestor_solicitudes')

from app.database import get_connection

conn = get_connection()
cursor = conn.cursor()

cursor.execute("""
IF NOT EXISTS (
    SELECT 1 FROM sys.objects
    WHERE object_id = OBJECT_ID(N'[dbo].[usuarios_solicitud]') AND type = N'U'
)
BEGIN
    CREATE TABLE [dbo].[usuarios_solicitud] (
        [id]           INT IDENTITY(1,1)  NOT NULL,
        [solicitud_id] INT                NOT NULL,
        [nombre]       NVARCHAR(200)      NOT NULL,
        [documento]    NVARCHAR(50)       NOT NULL,
        [correo]       NVARCHAR(200)      NOT NULL,
        [cedula]       NVARCHAR(50)       NULL,
        [unidad]       NVARCHAR(200)      NULL,
        [created_at]   DATETIME2(0)       NOT NULL CONSTRAINT [DF_us_created] DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT [PK_usuarios_solicitud] PRIMARY KEY CLUSTERED ([id] ASC),
        CONSTRAINT [FK_us_solicitud] FOREIGN KEY ([solicitud_id])
            REFERENCES [dbo].[solicitudes] ([solicitud_id])
            ON UPDATE CASCADE ON DELETE CASCADE
    );
    PRINT 'Tabla usuarios_solicitud creada.';
END
ELSE
BEGIN
    PRINT 'Tabla usuarios_solicitud ya existe.';
END
""")
conn.commit()
conn.close()
print("Done.")
