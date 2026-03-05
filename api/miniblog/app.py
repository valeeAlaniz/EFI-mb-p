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

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    user = Usuario.query.filter_by(correo=email).first()
    if user and check_password_hash(user.contrasena, password):
        token = create_access_token(identity=str(user.id), expires_delta=datetime.timedelta(days=1))
        # ACÁ ESTÁ LA MAGIA: Mandamos el token y el objeto user con tu nombre
        return jsonify({
            "token": token, 
            "user": {"id": user.id, "nombre": user.nombre, "email": user.correo}
        }), 200
    return jsonify({"message": "Credenciales inválidas"}), 401

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    if Usuario.query.filter_by(correo=email).first() or Usuario.query.filter_by(nombre=username).first():
        return jsonify({"message": "El usuario o correo ya existe"}), 400
    hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
    nuevo_usuario = Usuario(nombre=username, correo=email, contrasena=hashed_password)
    db.session.add(nuevo_usuario)
    db.session.commit()
    return jsonify({"message": "Registro exitoso"}), 201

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

            id_cat_elegida = data.get('categoria_id')
            if not id_cat_elegida:
                cat_general = Categoria.query.filter_by(nombre="General").first()
                id_cat_elegida = cat_general.id if cat_general else 1
            
            nuevo_post = Post(
                titulo=data.get('titulo'),
                contenido=data.get('contenido'),
                autor_id=int(current_user_id),
                categoria_id=id_cat_elegida 
            )
            
            db.session.add(nuevo_post)
            db.session.commit()
            return jsonify({"message": "¡Post creado con éxito!"}), 201
        except Exception as e:
            return jsonify({"message": str(e)}), 401

@app.route('/posts/<int:id>', methods=['DELETE'])
@jwt_required()
def borrar_post(id):
    current_user_id = get_jwt_identity()
    post = Post.query.get_or_404(id)
    if post.autor_id != int(current_user_id):
        return jsonify({"message": "No tienes permiso"}), 403
    db.session.delete(post)
    db.session.commit()
    return jsonify({"message": "Post eliminado"}), 200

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
        print("¡Base de datos lista y categorías del EFI cargadas!")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)