from flask import Flask, render_template, request, redirect, url_for, session
from db import get_connection
from flask_bcrypt import Bcrypt
from functools import wraps
from flask import jsonify

import jwt
import datetime

from flask_cors import CORS

app = Flask(__name__)
CORS(app)

app.secret_key = "clave_secreta_segura"
bcrypt = Bcrypt(app)

# -------------------------------
# DECORADOR: LOGIN REQUERIDO
# -------------------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function
# -------------------------------
# DECORADOR: SOLO ADMIN
# -------------------------------
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("rol") != "administrador":
            return "Acceso denegado", 403
        return f(*args, **kwargs)
    return decorated_function


@app.route('/', methods=['GET', 'POST'])
def inicio():
    #declaramos variable inicial vacio
    nombre = None

    # Si el formulario fue enviado
    if request.method == 'POST':
        # Capturamos el valor del input llamado "nombre"
        nombre = request.form['nombre']

    # Retornamos texto simple al navegador
    # Flask lo envía como respuesta HTTP
    #return "Hola Mundo desde Flask"
    return render_template('index.html', nombre=nombre)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        correo = request.form["correo"]
        clave = request.form["clave"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM usuarios_sistema WHERE correo = %s",
            (correo,)
        )

        usuario = cursor.fetchone()
        conn.close()

        if usuario:
            hash_db = usuario["clave"]

            # ✅ Evitar errores por tipo o espacios
            if isinstance(hash_db, bytes):
                hash_db = hash_db.decode("utf-8")

            hash_db = hash_db.strip()

            try:
                if bcrypt.check_password_hash(hash_db, clave):
                    session["usuario_id"] = usuario["id"]
                    session["rol"] = usuario.get("rol")
                    session["nombre"] = usuario.get("nombres")

                    return redirect(url_for("usuarios"))
            except ValueError:
                return "Error: hash inválido en la base de datos"

        return "Credenciales incorrectas"

    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/sistema/usuarios/nuevo", methods=["GET", "POST"])
@login_required
@admin_required
def usuarios_sistema_nuevo():
    if request.method == "POST":
        correo = request.form["correo"]
        nombres = request.form["nombres"]
        apellidos = request.form["apellidos"]
        rol = request.form["rol"]
        clave_hash = bcrypt.generate_password_hash("123456").decode("utf-8")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO usuarios_sistema
        (correo, nombres, apellidos, clave, rol)
        VALUES (%s, %s, %s, %s, %s)
        """, (correo, nombres, apellidos, clave_hash, rol))
        conn.commit()
        conn.close()
        return redirect(url_for("usuarios"))
    return render_template("usuarios_sistema_form.html")

@app.route("/cambiar_clave", methods=["GET", "POST"])
@login_required
def cambiar_clave():
    if request.method == "POST":
        nueva = request.form["nueva"]
        clave_hash = bcrypt.generate_password_hash(nueva).decode("utf-8")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE usuarios_sistema
            SET clave = %s
            WHERE id = %s
            """,
            (clave_hash, session["usuario_id"])
        )
        conn.commit()
        conn.close()

        return redirect(url_for("usuarios"))

    return render_template("cambiar_clave.html")

# -------------------------------
# INSCRIBIR ALUMNO EN CURSO
# (ADMIN Y ASISTENTE)
# -------------------------------
@app.route("/inscripciones/nueva", methods=["GET", "POST"])
@login_required
def inscripcion_nueva():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Obtener alumnos
    cursor.execute("SELECT id, nombre FROM usuarios")
    alumnos = cursor.fetchall()

    # Obtener cursos
    cursor.execute("SELECT id, nombre FROM cursos")
    cursos = cursor.fetchall()

    # Si el formulario fue enviado
    if request.method == "POST":
        alumno_id = request.form["alumno_id"]
        curso_id = request.form["curso_id"]

        cursor.execute(
            """
            INSERT INTO inscripciones (usuario_id, curso_id)
            VALUES (%s, %s)
            """,
            (alumno_id, curso_id)
        )
        conn.commit()
        conn.close()
        return redirect(url_for("inscripciones"))

    conn.close()
    return render_template(
        "inscripcion_form.html",
        alumnos=alumnos,
        cursos=cursos
    )

#------------------------------------------------------------------------------------------------
#para lectura de usuarios
@app.route('/usuarios')
def usuarios():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    # Consultamos todos los usuarios
    cursor.execute("SELECT * FROM usuarios")
    usuarios = cursor.fetchall()
    return render_template('usuarios.html', usuarios=usuarios)

@app.route('/usuarios/nuevo')
@login_required
def nuevo_usuario():
    return render_template('usuarios_form.html')

@app.route('/usuarios/guardar', methods=['POST'])
@login_required
def guardar_usuario():
    nombre = request.form['nombre']
    email = request.form['email']
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
    "INSERT INTO usuarios (nombre, email) VALUES (%s, %s)",
    (nombre, email)
    )
    conn.commit()
    return redirect('/usuarios')

@app.route('/usuarios/editar/<int:id>')
@login_required
def editar_usuario(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE id = %s", (id,))
    usuario = cursor.fetchone()
    return render_template('usuarios_form.html', usuario=usuario)

@app.route('/usuarios/actualizar/<int:id>', methods=['POST'])
@login_required
def actualizar_usuario(id):
    nombre = request.form['nombre']
    email = request.form['email']
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
    "UPDATE usuarios SET nombre=%s, email=%s WHERE id=%s",
    (nombre, email, id)
    )
    conn.commit()
    return redirect('/usuarios')

@app.route('/usuarios/eliminar/<int:id>')
@login_required
def eliminar_usuario(id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM usuarios WHERE id = %s", (id,))
    conn.commit()
    return redirect('/usuarios')

@app.route('/inscripciones')
def inscripciones():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
    SELECT i.id, u.nombre AS usuario, c.nombre AS curso, i.fecha_inscripcion
    FROM inscripciones i
    JOIN usuarios u ON i.usuario_id = u.id
    JOIN cursos c ON i.curso_id = c.id
    """)
    data = cursor.fetchall()
    return render_template('inscripciones.html', inscripciones=data)

# CURSOS
@app.route('/cursos')
def cursos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM cursos")
    cursos = cursor.fetchall()
    return render_template('cursos.html', cursos=cursos)

# Nuevo curso
@app.route('/cursos/nuevo')
@login_required
@admin_required
def nuevo_curso():
    return render_template('cursos_form.html')

# Guardar curso
@app.route('/cursos/guardar', methods=['POST'])
@login_required
@admin_required
def guardar_curso():
    nombre = request.form['nombre']
    descripcion = request.form['descripcion']
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO cursos (nombre, descripcion) VALUES (%s, %s)",
        (nombre, descripcion)
    )
    conn.commit()
    return redirect('/cursos')

# Editar curso
@app.route('/cursos/editar/<int:id>')
@login_required
@admin_required
def editar_curso(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM cursos WHERE id = %s", (id,))
    curso = cursor.fetchone()
    return render_template('cursos_form.html', curso=curso)

# Actualizar curso
@app.route('/cursos/actualizar/<int:id>', methods=['POST'])
@login_required
@admin_required
def actualizar_curso(id):
    nombre = request.form['nombre']
    descripcion = request.form['descripcion']
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE cursos SET nombre=%s, descripcion=%s WHERE id=%s",
        (nombre, descripcion, id)
    )
    conn.commit()
    return redirect('/cursos')

# Eliminar curso
@app.route('/cursos/eliminar/<int:id>')
@login_required
@admin_required
def eliminar_curso(id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM cursos WHERE id=%s", (id,))
    conn.commit()
    return redirect('/cursos')

# REGISTRAR ALUMNOS
@app.route('/inscripciones/nueva')
@login_required
def nueva_inscripcion():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM usuarios")
    usuarios = cursor.fetchall()

    cursor.execute("SELECT * FROM cursos")
    cursos = cursor.fetchall()

    return render_template(
        'inscripciones_form.html',
        usuarios=usuarios,
        cursos=cursos
    )

# GUARDAR 
@app.route('/inscripciones/guardar', methods=['POST'])
@login_required
def guardar_inscripcion():
    usuario_id = request.form['usuario_id']
    curso_id = request.form['curso_id']

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO inscripciones (usuario_id, curso_id, fecha_inscripcion)
           VALUES (%s, %s, CURDATE())""",
        (usuario_id, curso_id)
    )
    conn.commit()
    return redirect('/inscripciones')

#JWT

JWT_SECRET = "mi_clave_secreta_jwt"
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60

def generar_token(usuario):
    payload = {
        "usuario_id": usuario["id"],
        "rol": usuario["rol"],
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=JWT_EXPIRE_MINUTES)
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token

#LOGIN PARA API
@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json()

    correo = data.get("correo")
    clave = data.get("clave")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM usuarios_sistema WHERE correo = %s",
        (correo,)
    )
    usuario = cursor.fetchone()
    conn.close()

    if usuario and bcrypt.check_password_hash(usuario["clave"], clave):
        token = generar_token(usuario)

        return jsonify({
            "mensaje": "Login correcto",
            "token": token
        })

    return jsonify({"error": "Credenciales incorrectas"}), 401

#DECORADOR 
def jwt_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")

        if not auth_header:
            return jsonify({"error": "Token requerido"}), 401

        return f(*args, **kwargs)
    return decorated

def jwt_admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        
        if not auth_header:
            return jsonify({"error": "Token requerido"}), 401

        # Validar rol en sesión
        if session.get("rol") != "administrador":
            return "Acceso denegado", 403

        return f(*args, **kwargs)

    return decorated

#USUARIOS
# 2.1. LISTAR USUARIOS (GET)
@app.route("/api/usuarios", methods=["GET"])
def api_listar_usuarios():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios")
    data = cursor.fetchall()
    conn.close()

    return jsonify({
        "status": "ok",
        "data": data
    })

# 2.2. OBTENER USUARIO POR ID (GET)
@app.route("/api/usuarios/<int:id>", methods=["GET"])
def api_obtener_usuario(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE id = %s", (id,))
    usuario = cursor.fetchone()
    conn.close()

    if usuario is None:
        return jsonify({
            "status": "error",
            "message": "Usuario no encontrado"
        }), 404

    return jsonify({
        "status": "ok",
        "data": usuario
    })

# 2.3. CREAR USUARIO (POST)
@app.route("/api/usuarios", methods=["POST"])
@jwt_required
def api_crear_usuario():
    data = request.get_json()

    nombre = data.get("nombre")
    email = data.get("email")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
    "INSERT INTO usuarios (nombre, email) VALUES (%s, %s)",
    (nombre, email)
    )
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Usuario creado correctamente"
    }), 201

#2.4. ACTUALIZAR USUARIO (PUT)
@app.route("/api/usuarios/<int:id>", methods=["DELETE"])
@jwt_required
def api_eliminar_usuario(id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM usuarios WHERE id = %s", (id,))
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Usuario eliminado"
    })  

# CURSOS
# 2.1. LISTAR (GET)
@app.route("/api/cursos", methods=["GET"])
def api_listar_cursos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM cursos")
    data = cursor.fetchall()
    conn.close()

    return jsonify({
        "status": "ok",
        "data": data
    })

# 2.2. OBTENER POR ID (GET)
@app.route("/api/cursos/<int:id>", methods=["GET"])
def api_obtener_cursos(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM cursos WHERE id = %s", (id,))
    curso = cursor.fetchone()
    conn.close()

    if curso is None:
        return jsonify({
            "status": "error",
            "message": "Curso no encontrado"
        }), 404

    return jsonify({
        "status": "ok",
        "data": curso
    })

# 2.3. CREAR (POST)
@app.route("/api/cursos", methods=["POST"])
@jwt_admin_required
def api_crear_curso():
    data = request.get_json()

    nombre = data.get("nombre")
    descripcion = data.get("descripcion")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
    "INSERT INTO cursos (nombre, descripcion) VALUES (%s, %s)",
    (nombre, descripcion)
    )
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Curso creado correctamente"
    }), 201

#2.4. ACTUALIZAR (PUT)
@app.route("/api/cursos/<int:id>", methods=["DELETE"])
@jwt_required
def api_eliminar_curso(id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM cursos WHERE id = %s", (id,))
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Curso eliminado"
    })

## Inscripciones
# 2.1. LISTAR (GET)
@app.route("/api/inscripciones", methods=["GET"])
def api_listar_inscripciones():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM inscripciones")
    data = cursor.fetchall()

    conn.close()

    return jsonify({
        "status": "ok",
        "data": data
    })

# 2.2. OBTENER POR ID (GET)
@app.route("/api/inscripciones/<int:id>", methods=["GET"])
def api_obtener_inscripcion(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM inscripciones WHERE id = %s",
        (id,)
    )
    usuario = cursor.fetchone()
    conn.close()

    if usuario is None:
        return jsonify({
            "status": "error",
            "message": "Inscripción no encontrada"
        }), 404

    return jsonify({
        "status": "ok",
        "data": usuario
    })

# 2.3. CREAR (POST)
@app.route("/api/inscripciones", methods=["POST"])
@jwt_required
def api_crear_inscripcion():
    data = request.get_json()

    usuario = data.get("usuario_id")
    curso_id = data.get("curso_id")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO inscripciones (usuario_id, curso_id) VALUES (%s, %s)",
        (usuario, curso_id)
    )

    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Inscripción creada correctamente"
    }), 201

#2.4. ACTUALIZAR (PUT)
@app.route("/api/inscripciones/<int:id>", methods=["DELETE"])
@jwt_required
def api_eliminar_inscripcion(id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM inscripciones WHERE id = %s",
        (id,)
    )

    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "message": "Inscripción eliminada"
    })



if __name__ == '__main__':
# Inicia el servidor de desarrollo
# debug=True permite ver errores detallados
    app.run(debug=True)
