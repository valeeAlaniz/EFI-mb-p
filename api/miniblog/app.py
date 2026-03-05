from flask import Flask, request, jsonify
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Usuario, Post, Comentario, Categoria
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, verify_jwt_in_request
from flask_cors import CORS
import datetime

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:demo@localhost/miniblog'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'clave-super-secreta-para-el-proyecto-efi-valentina-2026' 

db.init_app(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)
CORS(app) 

# --- RUTAS DE USUARIOS ---

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    user = Usuario.query.filter_by(correo=email).first()
    
    if user and check_password_hash(user.contrasena, password):
        claims_extra = {
            "nombre": user.nombre,
            "email": user.correo,
            "rol": getattr(user, 'rol', 'usuario')
        }
        token = create_access_token(
            identity=str(user.id), 
            additional_claims=claims_extra, 
            expires_delta=datetime.timedelta(days=1)
        )
        return jsonify({"token": token}), 200
        
    return jsonify({"message": "Credenciales inválidas"}), 401

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    rol = data.get('role', 'usuario') 
    
    if Usuario.query.filter_by(correo=email).first() or Usuario.query.filter_by(nombre=username).first():
        return jsonify({"message": "El usuario o correo ya existe"}), 400
        
    hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
    nuevo_usuario = Usuario(nombre=username, correo=email, contrasena=hashed_password, rol=rol)
    db.session.add(nuevo_usuario)
    db.session.commit()
    return jsonify({"message": "Registro exitoso"}), 201

# --- RUTAS DE POSTS ---

@app.route('/posts', methods=['GET', 'POST'])
def manejar_posts():
    if request.method == 'GET':
        posts = Post.query.order_by(Post.fecha_creacion.desc()).all()
        lista_posts = []
        for p in posts:
            lista_posts.append({
                "id": p.id, 
                "titulo": p.titulo, 
                "contenido": p.contenido, 
                "autor_id": p.autor_id, # Enviamos ID para lógica de botones en React
                "autor": p.autor.nombre if p.autor else "Anónimo", 
                "categoria_id": p.categoria_id,
                "categoria_nombre": p.categoria.nombre if p.categoria else "General",
                "fecha": p.fecha_creacion.strftime('%d/%m/%Y')
            })
        return jsonify(lista_posts), 200

    if request.method == 'POST':
        try:
            verify_jwt_in_request()
            current_user_id = get_jwt_identity()
            data = request.get_json()
            
            nuevo_post = Post(
                titulo=data.get('titulo'),
                contenido=data.get('contenido'),
                autor_id=int(current_user_id),
                categoria_id=data.get('categoria_id', 1) 
            )
            db.session.add(nuevo_post)
            db.session.commit()
            return jsonify({"message": "¡Post creado!"}), 201
        except Exception as e:
            return jsonify({"message": str(e)}), 401
        
@app.route('/posts/<int:id>', methods=['PUT'])
@jwt_required()
def editar_post(id):
    current_user_id = get_jwt_identity()
    usuario_actual = Usuario.query.get(int(current_user_id))
    post = Post.query.get_or_404(id)
    
    if post.autor_id != int(current_user_id) and usuario_actual.rol != 'admin':
        return jsonify({"message": "No tienes permiso"}), 403
    
    data = request.get_json()
    post.titulo = data.get('titulo', post.titulo)
    post.contenido = data.get('contenido', post.contenido)
    post.categoria_id = data.get('categoria_id', post.categoria_id)
    db.session.commit()
    return jsonify({"message": "Post actualizado"}), 200

@app.route('/posts/<int:id>', methods=['DELETE'])
@jwt_required()
def borrar_post(id):
    current_user_id = get_jwt_identity()
    usuario_actual = Usuario.query.get(int(current_user_id))
    post = Post.query.get_or_404(id)
    
    if post.autor_id != int(current_user_id) and usuario_actual.rol != 'admin':
        return jsonify({"message": "No tienes permiso"}), 403
        
    db.session.delete(post)
    db.session.commit()
    return jsonify({"message": "Post eliminado"}), 200

# --- RUTAS DE COMENTARIOS (REVIEWS) ---

@app.route('/posts/<int:post_id>/comentarios', methods=['GET', 'POST'])
def manejar_comentarios(post_id):
    if request.method == 'GET':
        comentarios = Comentario.query.filter_by(post_id=post_id).all()
        return jsonify([{
            "id": c.id,
            "texto": c.texto,
            "autor": c.autor.nombre,
            "autor_id": c.autor_id,
            "fecha": c.fecha_creacion.strftime('%d/%m/%Y %H:%M')
        } for c in comentarios]), 200

    if request.method == 'POST':
        verify_jwt_in_request()
        current_user_id = get_jwt_identity()
        data = request.get_json()
        nuevo = Comentario(texto=data.get('texto'), autor_id=int(current_user_id), post_id=post_id)
        db.session.add(nuevo)
        db.session.commit()
        return jsonify({"message": "Comentario añadido"}), 201

@app.route('/comentarios/<int:id>', methods=['PUT', 'DELETE'])
@jwt_required()
def acciones_comentario(id):
    current_user_id = get_jwt_identity()
    usuario_actual = Usuario.query.get(int(current_user_id))
    comentario = Comentario.query.get_or_404(id)

    if comentario.autor_id != int(current_user_id) and usuario_actual.rol != 'admin':
        return jsonify({"message": "Sin permiso"}), 403

    if request.method == 'DELETE':
        db.session.delete(comentario)
        db.session.commit()
        return jsonify({"message": "Comentario borrado"}), 200
    
    if request.method == 'PUT':
        data = request.get_json()
        comentario.texto = data.get('texto', comentario.texto)
        db.session.commit()
        return jsonify({"message": "Comentario editado"}), 200

# --- UTILIDADES ---

@app.route('/categorias', methods=['GET'])
def obtener_categorias():
    categorias = Categoria.query.all()
    return jsonify([{"id": c.id, "nombre": c.nombre} for c in categorias]), 200

def init_db():
    with app.app_context():
        db.create_all()
        categorias_efi = ['General', 'Tecnología', 'Viajes', 'Cocina', 'Deportes', 'Cine', 'Música']
        for nombre_cat in categorias_efi:
            existe = Categoria.query.filter_by(nombre=nombre_cat).first()
            if not existe:
                db.session.add(Categoria(nombre=nombre_cat))
        db.session.commit()
        print("¡Base de datos lista!")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)