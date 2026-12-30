"""Velox.ai API: authentication, learning library and AI generation."""
from __future__ import annotations
import os, tempfile, uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from pipeline import PipelineError, summarize_content, summarize_uploaded_file, _openrouter_completion

load_dotenv(Path(__file__).with_name('.env'))
db = SQLAlchemy()
class User(db.Model):
    id=db.Column(db.String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    name=db.Column(db.String(100),nullable=False); email=db.Column(db.String(255),unique=True,nullable=False,index=True)
    password_hash=db.Column(db.String(255),nullable=False); created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
class Document(db.Model):
    id=db.Column(db.String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    user_id=db.Column(db.String(36),db.ForeignKey('user.id'),nullable=False,index=True)
    title=db.Column(db.String(240),nullable=False); source_type=db.Column(db.String(30),default='text')
    content=db.Column(db.Text,default=''); summary=db.Column(db.Text,default=''); created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
class Activity(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.String(36),db.ForeignKey('user.id'),index=True)
    kind=db.Column(db.String(40)); created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
class FlashcardSet(db.Model):
    id=db.Column(db.String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    user_id=db.Column(db.String(36),db.ForeignKey('user.id'),nullable=False,index=True)
    title=db.Column(db.String(240),nullable=False,default='Study flashcards')
    content=db.Column(db.Text,default='')
    output=db.Column(db.Text,nullable=False)
    created_at=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))

def create_app():
    app=Flask(__name__)
    secret_key = os.getenv('VELOX_SECRET_KEY', '').strip()
    if not secret_key:
        if os.getenv('FLASK_ENV', '').lower() == 'production' or os.getenv('VELOX_ENV', '').lower() == 'production':
            raise RuntimeError('VELOX_SECRET_KEY must be set in production.')
        secret_key = 'dev-only-change-me'
    app.config['SECRET_KEY'] = secret_key
    db_url = os.getenv('DATABASE_URL', '').strip()
    if not db_url:
        db_url = 'sqlite:///' + str(Path(__file__).with_name('velox.db'))
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql+psycopg://', 1)
    elif db_url.startswith('postgresql://'):
        db_url = db_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    app.config['SQLALCHEMY_DATABASE_URI']=db_url; app.config['SQLALCHEMY_TRACK_MODIFICATIONS']=False
    app.config['MAX_CONTENT_LENGTH']=int(os.getenv('VELOX_MAX_UPLOAD_MB','30'))*1024*1024
    db.init_app(app)
    CORS(app,resources={r'/api/*':{'origins':[x.strip() for x in os.getenv('VELOX_CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',')]}})
    serializer=URLSafeTimedSerializer(app.config['SECRET_KEY'])
    with app.app_context(): db.create_all()
    def token_for(user): return serializer.dumps({'uid':user.id})
    def auth_required(fn):
        @wraps(fn)
        def wrapped(*a,**kw):
            raw=request.headers.get('Authorization','').removeprefix('Bearer ').strip()
            if not raw:return jsonify(error='Please sign in to continue.'),401
            try: uid=serializer.loads(raw,max_age=60*60*24*14)['uid']
            except (BadSignature,SignatureExpired):return jsonify(error='Your session expired. Please sign in again.'),401
            g.user=db.session.get(User,uid)
            if not g.user:return jsonify(error='Account not found.'),401
            return fn(*a,**kw)
        return wrapped
    @app.get('/health')
    def health(): return jsonify(status='ok',service='velox-ai',ai_provider_configured=bool(os.getenv('OPENROUTER_API_KEY','').strip()),database='connected')
    @app.post('/api/auth/register')
    def register():
        d=request.get_json() or {}; name=str(d.get('name','')).strip(); email=str(d.get('email','')).strip().lower(); pw=str(d.get('password',''))
        if len(name)<2 or '@' not in email or len(pw)<8:return jsonify(error='Enter a name, valid email and password of at least 8 characters.'),400
        if User.query.filter_by(email=email).first():return jsonify(error='An account with this email already exists.'),409
        u=User(name=name,email=email,password_hash=generate_password_hash(pw));db.session.add(u);db.session.commit()
        return jsonify(token=token_for(u),user={'id':u.id,'name':u.name,'email':u.email}),201
    @app.post('/api/auth/login')
    def login():
        d=request.get_json() or {};u=User.query.filter_by(email=str(d.get('email','')).strip().lower()).first()
        if not u or not check_password_hash(u.password_hash,str(d.get('password',''))):return jsonify(error='Email or password is incorrect.'),401
        return jsonify(token=token_for(u),user={'id':u.id,'name':u.name,'email':u.email})
    @app.get('/api/auth/me')
    @auth_required
    def me():return jsonify(user={'id':g.user.id,'name':g.user.name,'email':g.user.email})
    @app.get('/api/library')
    @auth_required
    def library():
        docs=Document.query.filter_by(user_id=g.user.id).order_by(Document.created_at.desc()).all()
        return jsonify(documents=[{'id':x.id,'title':x.title,'source_type':x.source_type,'summary':x.summary,'created_at':x.created_at.isoformat()} for x in docs])
    @app.delete('/api/library/<doc_id>')
    @auth_required
    def delete_doc(doc_id):
        x=Document.query.filter_by(id=doc_id,user_id=g.user.id).first_or_404();db.session.delete(x);db.session.commit();return jsonify(ok=True)
    @app.post('/api/summarize')
    @auth_required
    def summarize():
        typ=(request.form.get('input_type') if request.content_type and 'multipart' in request.content_type else (request.get_json(silent=True) or {}).get('input_type','')).lower()
        if request.content_type and 'multipart' in request.content_type:
            f=request.files.get('file')
            if not f or not f.filename:return jsonify(error='Choose a PDF or DOCX file.'),400
            typ=Path(secure_filename(f.filename)).suffix.lower().lstrip('.')
            if typ not in {'pdf','docx'}:return jsonify(error='Only PDF and DOCX are supported.'),400
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(delete=False,suffix='.'+typ) as t:tmp=t.name;f.save(t)
                result=summarize_uploaded_file(tmp,typ); source=f.filename
            finally:
                if tmp and os.path.exists(tmp):os.remove(tmp)
        else:
            d=request.get_json() or {};source=d.get('input_source','')
            if not isinstance(source,str) or not source.strip():return jsonify(error='Please provide text or a YouTube URL.'),400
            result=summarize_content(typ,source)
        result['source_type']=typ;result['title']=Path(str(source)).name[:180] if typ in {'pdf','docx'} else (str(source)[:70]+'…' if len(str(source))>70 else str(source))
        return jsonify(result)
    @app.post('/api/ai/generate')
    @auth_required
    def generate():
        d=request.get_json() or {};kind=d.get('kind','');content=str(d.get('content','')).strip();title=str(d.get('title','Study material'))
        if len(content)<40:return jsonify(error='Add more study material so the AI can generate useful content.'),400
        prompts={'tutor':'Answer as a patient expert tutor. Use only the supplied study material where possible. Explain clearly, cite section ideas, and say when information is absent.','quiz':'Create 8 varied multiple-choice questions from the material. Give four options and mark the correct answer with a short explanation.','flashcards':'Create 10 concise flashcards. Format each as FRONT: ... and BACK: ...','notes':'Convert the material into structured study notes with title, overview, key concepts, definitions, examples and a quick revision section.'}
        if kind not in prompts:return jsonify(error='Unsupported AI task.'),400
        user_prompt=f"Material title: {title}\n\nMaterial:\n{content[:28000]}\n\nTask: {prompts[kind]}"
        try: output=_openrouter_completion(user_prompt)
        except PipelineError as e:return jsonify(error=str(e)),502
        db.session.add(Activity(user_id=g.user.id,kind=kind));db.session.commit()
        return jsonify(output=output,kind=kind)
    @app.get('/api/flashcards')
    @auth_required
    def get_flashcards():
        sets=FlashcardSet.query.filter_by(user_id=g.user.id).order_by(FlashcardSet.created_at.desc()).all()
        return jsonify(flashcards=[{'id':x.id,'title':x.title,'content':x.content,'output':x.output,'created_at':x.created_at.isoformat()} for x in sets])

    @app.post('/api/flashcards')
    @auth_required
    def save_flashcards():
        d=request.get_json() or {}
        output=str(d.get('output','')).strip()
        if len(output)<10:return jsonify(error='Generate flashcards before saving them.'),400
        x=FlashcardSet(user_id=g.user.id,title=str(d.get('title','Study flashcards'))[:240],content=str(d.get('content','')),output=output)
        db.session.add(x);db.session.commit()
        return jsonify(id=x.id),201

    @app.post('/api/library')
    @auth_required
    def save_doc():
        d=request.get_json() or {};title=str(d.get('title','Untitled material'))[:240];content=str(d.get('content',''));summary=str(d.get('summary',''))
        x=Document(user_id=g.user.id,title=title,source_type=str(d.get('source_type','text')),content=content,summary=summary);db.session.add(x);db.session.commit();return jsonify(id=x.id),201
    @app.get('/api/dashboard')
    @auth_required
    def dashboard():
        docs=Document.query.filter_by(user_id=g.user.id).count();acts=Activity.query.filter_by(user_id=g.user.id).count()
        return jsonify(documents=docs,ai_sessions=acts,recent=[{'title':x.title,'type':x.source_type,'created_at':x.created_at.isoformat()} for x in Document.query.filter_by(user_id=g.user.id).order_by(Document.created_at.desc()).limit(5)])
    @app.errorhandler(PipelineError)
    def pipeline_error(e):return jsonify(error=str(e)),422
    @app.errorhandler(413)
    def too_large(e):return jsonify(error='Upload exceeds the configured size limit.'),413
    @app.errorhandler(404)
    def not_found(e):return jsonify(error='The requested API route was not found.'),404
    @app.errorhandler(500)
    def internal(e):app.logger.exception('Unhandled API error');return jsonify(error='Unexpected server error. Check backend logs.'),500
    return app
app=create_app()
if __name__=='__main__':app.run(host=os.getenv('VELOX_HOST','127.0.0.1'),port=int(os.getenv('VELOX_PORT','5000')),debug=os.getenv('VELOX_DEBUG','false').lower()=='true')
