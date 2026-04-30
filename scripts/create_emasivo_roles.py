"""
Script para crear roles específicos de EMASIVO 10 y EMASIVO 16
Estos roles restringen el acceso solo a las unidades correspondientes
"""
import sys
sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update, execute_query_single

def create_emasivo_roles():
    """Crea roles restringidos por EMASIVO"""
    
    sql_statements = [
        # Crear roles EMASIVO 10 y EMASIVO 16
        """
        IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'OPERADOR_EMASIVO10')
            INSERT INTO rol (codigo, nombre, activo)
            VALUES ('OPERADOR_EMASIVO10', 'Operador EMASIVO 10', 1);
        """,
        """
        IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'OPERADOR_EMASIVO16')
            INSERT INTO rol (codigo, nombre, activo)
            VALUES ('OPERADOR_EMASIVO16', 'Operador EMASIVO 16', 1);
        """,
        
        # Crear tabla de restricciones de rol-unidad si no existe
        """
        IF NOT EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'rol_unidad_restriccion')
        BEGIN
            CREATE TABLE rol_unidad_restriccion (
                restriccion_id INT PRIMARY KEY IDENTITY(1,1),
                rol_id INT NOT NULL,
                unidad_id INT NOT NULL,
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (rol_id) REFERENCES rol(rol_id) ON DELETE CASCADE,
                FOREIGN KEY (unidad_id) REFERENCES unidad_funcional(unidad_id) ON DELETE CASCADE,
                UNIQUE(rol_id, unidad_id)
            );
        END
        """,
        
        # Asignar permisos de solicitud a ambos roles
        """
        DECLARE @rol_e10 INT = (SELECT rol_id FROM rol WHERE codigo = 'OPERADOR_EMASIVO10');
        DECLARE @rol_e16 INT = (SELECT rol_id FROM rol WHERE codigo = 'OPERADOR_EMASIVO16');
        DECLARE @perm_sol_create INT = (
            SELECT p.permiso_id
            FROM permiso p
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id
            WHERE m.codigo = 'solicitud' AND p.accion = 'create'
        );
        DECLARE @perm_sol_view INT = (
            SELECT p.permiso_id
            FROM permiso p
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id
            WHERE m.codigo = 'solicitud' AND p.accion = 'view'
        );
        
        IF @rol_e10 IS NOT NULL AND @perm_sol_create IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_permiso WHERE rol_id = @rol_e10 AND permiso_id = @perm_sol_create)
        BEGIN
            INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (@rol_e10, @perm_sol_create);
        END
        
        IF @rol_e10 IS NOT NULL AND @perm_sol_view IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_permiso WHERE rol_id = @rol_e10 AND permiso_id = @perm_sol_view)
        BEGIN
            INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (@rol_e10, @perm_sol_view);
        END
        
        IF @rol_e16 IS NOT NULL AND @perm_sol_create IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_permiso WHERE rol_id = @rol_e16 AND permiso_id = @perm_sol_create)
        BEGIN
            INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (@rol_e16, @perm_sol_create);
        END
        
        IF @rol_e16 IS NOT NULL AND @perm_sol_view IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_permiso WHERE rol_id = @rol_e16 AND permiso_id = @perm_sol_view)
        BEGIN
            INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (@rol_e16, @perm_sol_view);
        END
        """,
        
        # Asignar unidad EMASIVO 10 solo al rol OPERADOR_EMASIVO10
        """
        DECLARE @rol_e10 INT = (SELECT rol_id FROM rol WHERE codigo = 'OPERADOR_EMASIVO10');
        DECLARE @unidad_e10 INT = (SELECT unidad_id FROM unidad_funcional WHERE nombre = 'EMASIVO 10');
        
        IF @rol_e10 IS NOT NULL AND @unidad_e10 IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_unidad_restriccion WHERE rol_id = @rol_e10 AND unidad_id = @unidad_e10)
        BEGIN
            INSERT INTO rol_unidad_restriccion (rol_id, unidad_id) VALUES (@rol_e10, @unidad_e10);
        END
        """,
        
        # Asignar unidad EMASIVO 16 solo al rol OPERADOR_EMASIVO16
        """
        DECLARE @rol_e16 INT = (SELECT rol_id FROM rol WHERE codigo = 'OPERADOR_EMASIVO16');
        DECLARE @unidad_e16 INT = (SELECT unidad_id FROM unidad_funcional WHERE nombre = 'EMASIVO 16');
        
        IF @rol_e16 IS NOT NULL AND @unidad_e16 IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM rol_unidad_restriccion WHERE rol_id = @rol_e16 AND unidad_id = @unidad_e16)
        BEGIN
            INSERT INTO rol_unidad_restriccion (rol_id, unidad_id) VALUES (@rol_e16, @unidad_e16);
        END
        """,
    ]
    
    for idx, sql in enumerate(sql_statements, 1):
        try:
            execute_update(sql)
            print(f"✓ Paso {idx}: Ejecutado exitosamente")
        except Exception as e:
            print(f"✗ Paso {idx}: Error - {str(e)}")
            return False
    
    # Verificación final
    print("\n📋 Verificación final:")
    try:
        e10 = execute_query_single("SELECT COUNT(1) FROM rol WHERE codigo = 'OPERADOR_EMASIVO10'")
        e16 = execute_query_single("SELECT COUNT(1) FROM rol WHERE codigo = 'OPERADOR_EMASIVO16'")
        
        print(f"  ✓ Rol OPERADOR_EMASIVO10: {'Creado' if e10[0] > 0 else 'No encontrado'}")
        print(f"  ✓ Rol OPERADOR_EMASIVO16: {'Creado' if e16[0] > 0 else 'No encontrado'}")
        
        return True
    except Exception as e:
        print(f"  ✗ Error en verificación: {str(e)}")
        return False

if __name__ == "__main__":
    print("🔄 Creando roles EMASIVO...\n")
    success = create_emasivo_roles()
    
    if success:
        print("\n✅ Roles EMASIVO creados exitosamente.")
        print("\nℹ️  Próximos pasos:")
        print("  1. Asigna estos roles a usuarios operativos desde la sección de Roles y Permisos")
        print("  2. Los operadores solo verán las unidades autorizadas al crear solicitudes")
    else:
        print("\n❌ Hubo errores al crear los roles.")
        sys.exit(1)
