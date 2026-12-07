from flask import Flask, request, session, redirect, render_template_string, abort, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os, secrets, datetime, smtplib, time, hashlib, ssl
from email.message import EmailMessage
app=Flask(__name__); app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS')=='1')
def db():
 c=sqlite3.connect(os.getenv('DATABASE','tutor.db')); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
with db() as c:
 c.executescript('''CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY,name TEXT,password TEXT,verified INTEGER DEFAULT 0,token TEXT,admin INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS tutors(id INTEGER PRIMARY KEY,name TEXT,email TEXT,levels TEXT,subjects TEXT,active INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY,tutor INTEGER REFERENCES tutors(id),day TEXT,time TEXT,room TEXT,active INTEGER DEFAULT 1,UNIQUE(tutor,day)); CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,slot INTEGER REFERENCES slots(id),email TEXT REFERENCES users(email),level TEXT,subject TEXT,chapter TEXT,details TEXT,status TEXT DEFAULT 'confirmed',presence TEXT DEFAULT ''); DROP INDEX IF EXISTS one_booking;''')
 if 'student_class' not in [r[1] for r in c.execute('PRAGMA table_info(bookings)')]: c.execute("ALTER TABLE bookings ADD COLUMN student_class TEXT NOT NULL DEFAULT ''")
 if 'grade' not in [r[1] for r in c.execute('PRAGMA table_info(tutors)')]: c.execute("ALTER TABLE tutors ADD COLUMN grade TEXT NOT NULL DEFAULT ''")
 for col,typ in [('token_expiry','INTEGER DEFAULT 0'),('reset_hash','TEXT'),('reset_expiry','INTEGER DEFAULT 0'),('version','INTEGER DEFAULT 0'),('suspended','INTEGER DEFAULT 0'),('temporary','INTEGER DEFAULT 0')]:
  if col not in [r[1] for r in c.execute('PRAGMA table_info(users)')]:c.execute('ALTER TABLE users ADD COLUMN '+col+' '+typ)
 c.execute('CREATE TABLE IF NOT EXISTS email_log(id INTEGER PRIMARY KEY, recipient TEXT, subject TEXT, success INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP)')
 if os.getenv('ADMIN_EMAIL') and os.getenv('ADMIN_PASSWORD'):
  c.execute('INSERT OR IGNORE INTO users(email,name,password,verified,token,admin) VALUES(?,?,?,1,NULL,1)',(os.environ['ADMIN_EMAIL'].lower(),'Administration',generate_password_hash(os.environ['ADMIN_PASSWORD'])))
LEVELS=['Seconde','Première']; SUBJECTS=['Mathématiques','Français','Anglais','Espagnol','Allemand','Histoire-géographie','Physique-chimie','SVT','SES','HGGSP','NSI','HLP','LLCE','Enseignement scientifique','Philosophie','Arts plastiques','EPS','Autre']
def send_mail(to,subject,body):
 if not os.getenv('SMTP_HOST'): print('EMAIL NON ENVOYÉ (SMTP absent):',subject); return False
 try:
  m=EmailMessage(); m['From']=os.environ['SMTP_FROM']; m['To']=to; m['Subject']=subject; m.set_content(body)
  port=int(os.getenv('SMTP_PORT','465'))
  client=smtplib.SMTP_SSL(os.environ['SMTP_HOST'],port,timeout=15,context=ssl.create_default_context()) if port==465 else smtplib.SMTP(os.environ['SMTP_HOST'],port,timeout=15)
  with client as s:
   if port!=465:s.starttls(context=ssl.create_default_context())
   s.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']); s.send_message(m)
  return True
 except Exception: app.logger.exception('SMTP'); return False
def mail(to,subject,body):
 ok=send_mail(to,subject,body)
 with db() as c:c.execute('INSERT INTO email_log(recipient,subject,success) VALUES(?,?,?)',(to,subject,int(ok)))
 return ok
def digest(t):return hashlib.sha256(t.encode()).hexdigest()
def link(path):return (os.getenv('BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'http://localhost:5000').rstrip('/')+path
def school(e):return e.endswith('@blaisepascal-abidjan.com') and e.count('@')==1 and bool(e.split('@')[0])
def user():
 with db() as c:return c.execute('SELECT * FROM users WHERE email=? AND suspended=0 AND version=?',(session.get('email',''),session.get('version',0))).fetchone()
@app.before_request
def csrf():
 if 'csrf' not in session:session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']:abort(400)
 u=user()
 if u and u['temporary'] and request.endpoint not in ('change_password','logout','logo'):return redirect('/change-password')
def require(admin=False):
 u=user()
 if not u or not u['verified'] or (admin and not u['admin']):abort(403)
 return u
BASE='''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Tutor Exponentiel</title><style> *{box-sizing:border-box}body{margin:0;background:#faf9f4;color:#18365b;font:16px system-ui}header{background:white;border-bottom:1px solid #e5e4db;padding:14px 6%;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:15px}header strong{font-size:20px}nav{display:flex;gap:18px;align-items:center;flex-wrap:wrap}a{color:#1c4485;text-decoration:none;font-weight:600}main{max-width:1100px;margin:40px auto;padding:0 22px}h1{font-size:clamp(32px,5vw,58px);line-height:1.05;letter-spacing:-2px}h2{letter-spacing:-.6px}p{line-height:1.65} .hero{background:#f8efce;border-radius:24px;padding:40px;display:grid;grid-template-columns:1.3fr 1fr;align-items:center;gap:30px}.hero img{width:100%;border-radius:20px}.eyebrow{color:#328779;font-weight:800;letter-spacing:2px;font-size:12px}.card{background:white;border:1px solid #e5e4db;border-radius:18px;padding:24px;margin:16px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}label{display:block;font-weight:600;margin:12px 0 5px}input,select,textarea{width:100%;padding:12px;border:1px solid #cbd3d7;border-radius:9px;font:inherit;background:white}button,.btn{display:inline-block;background:#1c4485;color:white;border:0;border-radius:9px;padding:12px 18px;font:600 15px system-ui;cursor:pointer;margin-top:12px}button.secondary{background:#328779}small{color:#526578}.notice{background:#f8efce;padding:14px;border-radius:10px}footer{text-align:center;padding:30px;color:#526578}nav form{margin:0}nav button{margin:0}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #ddd}.scroll{overflow:auto}@media(max-width:650px){.hero{grid-template-columns:1fr;padding:24px}main{margin:20px auto}}</style><header><a href="/"><strong>Tutor Exponentiel</strong></a><nav><a href="/reserve">Réserver</a>{% if u %}<a href="/mes">Mes séances</a>{% if u.admin %}<a href="/admin">Administration</a>{% endif %}<form method="post" action="/logout"><input type="hidden" name="csrf" value="{{session.csrf}}"><button>Déconnexion</button></form>{% else %}<a href="/login">Connexion</a><a href="/register">Inscription</a>{% endif %}</nav></header><main>{% for m in get_flashed_messages() %}<p class="notice">{{m}}</p>{% endfor %}BODY</main><footer>Tutor Exponentiel · Lycée Français Blaise Pascal · Pour les élèves, par les élèves.</footer></html>'''
TOKEN='<input type="hidden" name="csrf" value="{{session.csrf}}">'
def page(body,**kw):return render_template_string(BASE.replace('BODY',body).replace('TOKEN',TOKEN),u=user(),levels=LEVELS,subjects=SUBJECTS,**kw)
@app.route('/logo.png')
def logo():return send_from_directory('.', 'logo.png')
@app.route('/')
def home():return page('''<section class="hero"><div><span class="eyebrow">LE CLUB DE TUTORAT DU LFBP</span><h1>Ensemble, allons plus loin.</h1><p>Besoin d’aide dans une matière ? Réserve une heure en petit groupe (4 élèves maximum) avec un élève-tuteur et progresse à ton rythme.</p><a class="btn" href="/reserve">Trouver mon tuteur →</a></div><img src="/logo.png" alt="Logo Tutor Exponentiel"></section><p>Mardi et jeudi · 17h–18h · Salles A4 et A5 (planning modifiable)</p><h2>Comment ça marche ?</h2><div class="grid">{% for title,desc in [('01 · Choisis ta matière','Indique ton niveau et la matière.'),('02 · Trouve ton tuteur','Sélectionne une disponibilité.'),('03 · Prépare ta séance','Précise ton chapitre et tes difficultés.')] %}<div class="card"><h3>{{title}}</h3><p>{{desc}}</p></div>{% endfor %}</div>''')
@app.route('/register',methods=['GET','POST'])
def register():
 if request.method=='POST':
  e=request.form['email'].strip().lower(); p=request.form['password']; n=request.form['name'].strip()
  if not e.endswith('@blaisepascal-abidjan.com') or e.count('@')!=1 or len(p)<10 or not n:flash('Adresse scolaire, nom et mot de passe de 10 caractères requis.');return redirect('/register')
  t=secrets.token_urlsafe(32)
  try:
   with db() as c:c.execute('INSERT INTO users(email,name,password,token,token_expiry) VALUES(?,?,?,?,?)',(e,n,generate_password_hash(p),digest(t),int(time.time())+86400))
  except sqlite3.IntegrityError:flash('Compte déjà existant.');return redirect('/login')
  ok=mail(e,'Vérifie ton compte',(os.getenv('BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'http://localhost:5000')+'/verify/'+t);flash('Vérifie ta boîte mail.' if ok else 'Compte créé, mais envoi indisponible. Contacte un administrateur.');return redirect('/login')
 return page('<div class="card"><h2>Créer un compte</h2><form method="post">TOKEN<label>Nom complet</label><input name="name" required><label>E-mail scolaire</label><input name="email" type="email" required><label>Mot de passe (10 caractères minimum)</label><input name="password" type="password" minlength="10" required><button>Créer mon compte</button></form></div>')
@app.route('/verify/<token>')
def verify(token):
 with db() as c:r=c.execute('UPDATE users SET verified=1,token=NULL WHERE token=? AND token_expiry>? AND suspended=0',(digest(token),int(time.time())));flash('Compte vérifié.' if r.rowcount else 'Lien invalide.')
 return redirect('/login')
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with db() as c:u=c.execute('SELECT * FROM users WHERE email=?',(request.form['email'].lower().strip(),)).fetchone()
  if u and check_password_hash(u['password'],request.form['password']) and u['verified'] and not u['suspended']:session.clear();session['email']=u['email'];session['version']=u['version'];return redirect('/admin' if u['admin'] else '/reserve')
  flash('Identifiants incorrects ou compte non vérifié.')
 return page('<div class="card"><h2>Connexion</h2><form method="post">TOKEN<label>E-mail</label><input name="email" type="email" required><label>Mot de passe</label><input name="password" type="password" required><button>Se connecter</button></form><p><a href="/recover">Mot de passe oublié / renvoyer la vérification</a></p><p>Adresse incorrecte ? Contacte le responsable du club.</p></div>')
@app.post('/logout')
def logout():session.clear();return redirect('/')
QUERY="""SELECT s.*,t.name,t.email AS tutor_email,t.levels,t.subjects,t.grade,(SELECT COUNT(*) FROM bookings b WHERE b.slot=s.id AND b.status='confirmed') AS occupied FROM slots s JOIN tutors t ON t.id=s.tutor WHERE s.active=1 AND t.active=1 AND s.day>=? AND (SELECT COUNT(*) FROM bookings b WHERE b.slot=s.id AND b.status='confirmed')<4 AND NOT EXISTS(SELECT 1 FROM bookings b WHERE b.slot=s.id AND b.status='confirmed' AND (b.level<>? OR b.subject<>?))"""
@app.route('/reserve',methods=['GET','POST'])
def reserve():
 if not user():return redirect('/login')
 u=require(); level=request.values.get('level','Seconde'); subject=request.values.get('subject','Mathématiques'); day=request.values.get('day',''); today=datetime.date.today().isoformat()
 with db() as c:rows=c.execute(QUERY,(today,level,subject)).fetchall()
 rows=[r for r in rows if level in r['levels'].split(',') and subject in r['subjects'].split(',') and (not day or day==r['day'])]
 if request.method=='POST':
  r=next((r for r in rows if str(r['id'])==request.form.get('slot')),None);ch=request.form.get('chapter','').strip();de=request.form.get('details','').strip(); cl=request.form.get('student_class','').strip()
  if not r or not ch or not de or not cl or level not in LEVELS or subject not in SUBJECTS:flash('Créneau indisponible ou formulaire incomplet.');return redirect('/reserve')
  try:
   with db() as c:c.execute('BEGIN IMMEDIATE'); valid=c.execute(QUERY+' AND s.id=?',(today,level,subject,r['id'])).fetchone(); assert valid and level in valid['levels'].split(',') and subject in valid['subjects'].split(','); assert not c.execute("SELECT 1 FROM bookings b JOIN slots s ON s.id=b.slot WHERE b.email=? AND s.day=? AND b.status='confirmed'",(u['email'],valid['day'])).fetchone(); c.execute('INSERT INTO bookings(slot,email,level,subject,chapter,details,student_class) VALUES(?,?,?,?,?,?,?)',(r['id'],u['email'],level,subject,ch,de,cl))
  except (sqlite3.IntegrityError,AssertionError):flash('Ce créneau vient d’être réservé.');return redirect('/reserve')
  msg=f"{u['name']} · {level} · {cl} · {subject}\n{r['day']} à {r['time']} · Salle {r['room']}\nTuteur : {r['name']}\nChapitre : {ch}\nDifficultés : {de}"
  a=mail(u['email'],'Réservation confirmée',msg);b=mail(r['tutor_email'],'Nouvelle séance à préparer',msg);flash('Réservation confirmée.'+(' E-mails envoyés.' if a and b else ' Notification e-mail indisponible.'));return redirect('/mes')
 return page('''<span class="eyebrow">TUTORAT EN GROUPE · 4 PLACES · 60 MIN</span><h2>Trouve ton tuteur</h2><form class="card" method="get"><div class="grid"><div><label>Niveau</label><select name="level">{% for x in levels %}<option {% if x==level %}selected{% endif %}>{{x}}</option>{% endfor %}</select></div><div><label>Matière</label><select name="subject">{% for x in subjects %}<option {% if x==subject %}selected{% endif %}>{{x}}</option>{% endfor %}</select></div><div><label>Date (facultatif)</label><input type="date" name="day" value="{{day}}"></div></div><button>Rechercher</button></form><form method="post">TOKEN<input type="hidden" name="level" value="{{level}}"><input type="hidden" name="subject" value="{{subject}}"><input type="hidden" name="day" value="{{day}}"><h2>{{rows|length}} disponibilité(s)</h2>{% for r in rows %}<div class="card"><label><input style="width:auto" type="radio" name="slot" value="{{r.id}}" required> {{r.name}} · {{r.grade}}</label><p>{{4-r.occupied}} place(s) libre(s) sur 4</p><p>{{r.day}} · {{r.time}} · Salle {{r.room}}</p></div>{% else %}<p>Aucun tuteur disponible.</p>{% endfor %}{% if rows %}<div class="card"><h2>Préparons ta séance</h2><label>Classe exacte *</label><input name="student_class" placeholder="Ex. 2nde 3" required><label>Chapitre à travailler *</label><input name="chapter" required><label>Difficultés rencontrées *</label><textarea name="details" required rows="4"></textarea><button>Confirmer ma réservation</button></div>{% endif %}</form>''',rows=rows,level=level,subject=subject,day=day)
@app.route('/mes')
def mine():
 u=require()
 with db() as c:rows=c.execute('SELECT b.*,s.day,s.time,s.room,t.name FROM bookings b JOIN slots s ON s.id=b.slot JOIN tutors t ON t.id=s.tutor WHERE b.email=? ORDER BY s.day DESC',(u['email'],)).fetchall()
 return page('''<h2>Mes séances</h2>{% for r in rows %}<div class="card"><h3>{{r.subject}} · {{r.name}}</h3><p>{{r.day}} à {{r.time}} · Salle {{r.room}} · {{r.status}}</p><p>{{r.chapter}} — {{r.details}}</p>{% if r.status=='confirmed' and r.day>=today %}<form method="post" action="/cancel/{{r.id}}">TOKEN<button>Annuler</button></form>{% endif %}</div>{% else %}<p>Aucune réservation.</p>{% endfor %}''',rows=rows,today=datetime.date.today().isoformat())
@app.post('/cancel/<int:id>')
def cancel(id):
 u=require()
 with db() as c:
  r=c.execute('SELECT b.*,s.day,t.email AS tutor_email FROM bookings b JOIN slots s ON s.id=b.slot JOIN tutors t ON t.id=s.tutor WHERE b.id=?',(id,)).fetchone()
  if not r or (r['email']!=u['email'] and not u['admin']) or r['day']<datetime.date.today().isoformat():abort(403)
  c.execute("UPDATE bookings SET status='cancelled' WHERE id=? AND status='confirmed'",(id,))
 mail(r['email'],'Séance annulée',r['day']);mail(r['tutor_email'],'Séance annulée',r['day']);return redirect('/admin' if u['admin'] else '/mes')
@app.route('/admin',methods=['GET','POST'])
def admin():
 require(True)
 if request.method=='POST':
  f=request.form; action=f.get('action')
  try:
   with db() as c:
    if action=='tutor':
     lv=f.getlist('levels');su=f.getlist('subjects');assert lv and su and set(lv)<=set(LEVELS) and set(su)<=set(SUBJECTS)
     assert f['email'].lower().endswith('@blaisepascal-abidjan.com') and f['name'].strip()
     assert f['grade'] in ['Première','Terminale']; c.execute('INSERT INTO tutors(name,email,levels,subjects,grade) VALUES(?,?,?,?,?)',(f['name'],f['email'].lower(),','.join(lv),','.join(su),f['grade']))
    elif action=='slot':
     assert datetime.date.fromisoformat(f['day'])>=datetime.date.today();datetime.time.fromisoformat(f['time']);c.execute('INSERT INTO slots(tutor,day,time,room) VALUES(?,?,?,?)',(f['tutor'],f['day'],f['time'],f['room']))
    elif action=='edit':
     assert datetime.date.fromisoformat(f['day'])>=datetime.date.today();datetime.time.fromisoformat(f['time']);c.execute("UPDATE slots SET day=?,time=?,room=? WHERE id=? AND NOT EXISTS(SELECT 1 FROM bookings WHERE slot=slots.id AND status='confirmed')",(f['day'],f['time'],f['room'],f['id']))
    elif action=='toggle':c.execute('UPDATE slots SET active=1-active WHERE id=?',(f['id'],))
    elif action=='presence':
     assert f['presence'] in ['Présent','Absent',''];c.execute('UPDATE bookings SET presence=? WHERE id=?',(f['presence'],f['id']))
   flash('Modification traitée. Les créneaux réservés doivent être annulés avant modification.')
  except (ValueError,AssertionError,sqlite3.IntegrityError):flash('Données invalides ou tuteur déjà programmé ce jour.')
  return redirect('/admin')
 with db() as c:
  tutors=c.execute('SELECT * FROM tutors').fetchall();slots=c.execute('SELECT s.*,t.name FROM slots s JOIN tutors t ON t.id=s.tutor ORDER BY day DESC').fetchall(); bookings=c.execute('SELECT b.*,s.day,s.time,t.name AS tutor,u.name AS student FROM bookings b JOIN slots s ON s.id=b.slot JOIN tutors t ON t.id=s.tutor JOIN users u ON u.email=b.email ORDER BY day DESC').fetchall()
 return page('''<span class="eyebrow">ESPACE ADMINISTRATEUR</span><h2>Tableau de bord</h2><p><a class="btn" href="/admin/accounts">Comptes élèves</a> <a class="btn" href="/admin/emails">Notifications</a></p><div class="grid">{% for n,label in [(tutors|length,'Tuteurs'),(slots|length,'Créneaux'),(bookings|selectattr('status','equalto','confirmed')|list|length,'Réservations confirmées')] %}<div class="card"><h2>{{n}}</h2>{{label}}</div>{% endfor %}</div><div class="grid"><form class="card" method="post">TOKEN<input type="hidden" name="action" value="tutor"><h3>Ajouter un tuteur</h3><label>Nom</label><input name="name" required><label>E-mail scolaire</label><input name="email" type="email" required><label>Classe du tuteur</label><select name="grade"><option>Première</option><option>Terminale</option></select><label>Niveaux enseignés</label>{% for x in levels %}<label><input style="width:auto" type="checkbox" name="levels" value="{{x}}"> {{x}}</label>{% endfor %}<label>Matières</label>{% for x in subjects %}<label><input style="width:auto" type="checkbox" name="subjects" value="{{x}}"> {{x}}</label>{% endfor %}<button>Ajouter</button></form><form class="card" method="post">TOKEN<input type="hidden" name="action" value="slot"><h3>Programmer une séance</h3><label>Tuteur</label><select name="tutor" required>{% for t in tutors %}<option value="{{t.id}}">{{t.name}}</option>{% endfor %}</select><label>Date</label><input type="date" name="day" required><label>Heure de début (60 min)</label><input type="time" name="time" value="17:00" required><label>Salle</label><input name="room" value="A4" required><button>Ouvrir le créneau</button></form></div><h2>Tuteurs</h2>{% for t in tutors %}<div class="card">{{t.name}} · {{t.levels}} · {{t.subjects}}</div>{% endfor %}<h2>Planning</h2>{% for s in slots %}<div class="card"><strong>{{s.name}} · {{'Ouvert' if s.active else 'Fermé'}}</strong><form method="post">TOKEN<input type="hidden" name="id" value="{{s.id}}"><div class="grid"><input type="date" name="day" value="{{s.day}}" required><input type="time" name="time" value="{{s.time}}" required><input name="room" value="{{s.room}}" required></div><button name="action" value="edit">Modifier</button> <button name="action" value="toggle">Ouvrir / fermer</button></form><form method="post" action="/admin/slot/{{s.id}}">TOKEN<button name="action" value="cancel" onclick="return confirm('Annuler toutes les réservations de cette séance ?')">Annuler la séance</button> <button name="action" value="delete" onclick="return confirm('Supprimer ce créneau vide ?')">Supprimer</button></form></div>{% endfor %}<h2>Inscriptions</h2><a href="/export">Exporter CSV</a>{% for b in bookings %}<div class="card"><strong>{{b.student}} → {{b.tutor}}</strong><p>{{b.day}} · {{b.time}} · {{b.level}} · {{b.student_class}} · {{b.subject}} · {{b.status}}</p><p>{{b.chapter}} — {{b.details}}</p><form method="post">TOKEN<input type="hidden" name="id" value="{{b.id}}"><select name="presence">{% for x in ['','Présent','Absent'] %}<option {% if x==b.presence %}selected{% endif %}>{{x}}</option>{% endfor %}</select><button name="action" value="presence">Enregistrer présence</button></form>{% if b.status=='confirmed' %}<form method="post" action="/cancel/{{b.id}}">TOKEN<button>Annuler la réservation</button></form>{% endif %}</div>{% endfor %}''',tutors=tutors,slots=slots,bookings=bookings)
@app.get('/export')
def export():
 require(True);import csv,io
 with db() as c:rows=c.execute('SELECT b.*,s.day,s.time,t.name AS tutor FROM bookings b JOIN slots s ON s.id=b.slot JOIN tutors t ON t.id=s.tutor').fetchall()
 out=io.StringIO();w=csv.writer(out);w.writerow(['id','slot','email','level','subject','chapter','details','status','presence','student_class','day','time','tutor']);w.writerows([["'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v for v in r] for r in rows]);return app.response_class(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=inscriptions.csv'})


def issue(e,kind):
 t=secrets.token_urlsafe(32); now=int(time.time())
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=? AND suspended=0',(e,)).fetchone()
  if not u:return False
  if kind=='verify':
   if u['verified']:return False
   c.execute('UPDATE users SET token=?,token_expiry=? WHERE email=?',(digest(t),now+86400,e))
  else:
   if not u['verified']:return False
   c.execute('UPDATE users SET reset_hash=?,reset_expiry=? WHERE email=?',(digest(t),now+1800,e))
 return mail(e,'Vérification du compte' if kind=='verify' else 'Réinitialisation du mot de passe',link('/'+kind+'/'+t))
@app.route('/recover',methods=['GET','POST'])
def recover():
 if request.method=='POST':
  e=request.form['email'].strip().lower(); kind=request.form.get('kind')
  if kind in ('verify','reset') and school(e):
   with db() as c:recent=c.execute("SELECT 1 FROM email_log WHERE recipient=? AND created>datetime('now','-2 minutes')",(e,)).fetchone()
   if not recent:issue(e,kind)
  flash('Si le compte est éligible, un lien sera envoyé. En cas de problème, contacte le club.');return redirect('/login')
 return page('<div class="card"><h2>Récupérer mon compte</h2><form method="post">TOKEN<label>E-mail scolaire</label><input type="email" name="email" required><button name="kind" value="reset">Réinitialiser le mot de passe</button> <button name="kind" value="verify">Renvoyer la vérification</button></form></div>')
@app.route('/reset/<token>',methods=['GET','POST'])
def reset(token):
 with db() as c:u=c.execute('SELECT * FROM users WHERE reset_hash=? AND reset_expiry>? AND suspended=0',(digest(token),int(time.time()))).fetchone()
 if not u:flash('Lien expiré ou invalide.');return redirect('/recover')
 if request.method=='POST':
  pw=request.form['password']
  if len(pw)<10 or len(pw)>256:flash('Mot de passe de 10 à 256 caractères requis.');return redirect(request.path)
  with db() as c:r=c.execute('UPDATE users SET password=?,reset_hash=NULL,reset_expiry=0,version=version+1,temporary=0 WHERE email=? AND reset_hash=? AND reset_expiry>?',(generate_password_hash(pw),u['email'],digest(token),int(time.time())))
  session.clear();flash('Mot de passe modifié.' if r.rowcount else 'Lien invalide.');return redirect('/login')
 return page('<div class="card"><h2>Nouveau mot de passe</h2><form method="post">TOKEN<input type="password" name="password" minlength="10" maxlength="256" required><button>Enregistrer</button></form></div>')
@app.route('/change-password',methods=['GET','POST'])
def change_password():
 u=require()
 if request.method=='POST':
  pw=request.form['password']
  if 10<=len(pw)<=256 and check_password_hash(u['password'],request.form['old']):
   with db() as c:c.execute('UPDATE users SET password=?,temporary=0,version=version+1,reset_hash=NULL WHERE email=?',(generate_password_hash(pw),u['email']))
   session.clear();flash('Mot de passe modifié.');return redirect('/login')
  flash('Mot de passe actuel incorrect ou nouveau mot de passe invalide.')
 return page('<div class="card"><h2>Changer mon mot de passe</h2><form method="post">TOKEN<label>Mot de passe actuel</label><input type="password" name="old" required><label>Nouveau mot de passe</label><input type="password" name="password" minlength="10" required><button>Enregistrer</button></form></div>')
@app.route('/admin/accounts',methods=['GET','POST'])
def accounts():
 require(True)
 if request.method=='POST':
  f=request.form;e=f['email'];a=f['action']
  with db() as c:u=c.execute('SELECT * FROM users WHERE email=? AND admin=0',(e,)).fetchone()
  if not u:abort(404)
  if a in ('verify','reset'):
   flash('Lien envoyé.' if issue(e,a) else 'Envoi impossible ou compte non éligible. Consulte les notifications.');return redirect('/admin/accounts')
  try:
   with db() as c:
    c.execute('BEGIN IMMEDIATE')
    if a=='manual':c.execute('UPDATE users SET verified=1,token=NULL WHERE email=? AND admin=0',(e,))
    elif a=='suspend':c.execute('UPDATE users SET suspended=1-suspended,version=version+1,reset_hash=NULL WHERE email=? AND admin=0',(e,))
    elif a=='temporary':
     pw=secrets.token_urlsafe(18);c.execute('UPDATE users SET password=?,temporary=1,version=version+1,reset_hash=NULL WHERE email=? AND admin=0',(generate_password_hash(pw),e))
    elif a=='edit':
     new=f['new_email'].strip().lower();name=f['name'].strip()
     if not school(new) or not name:raise ValueError()
     if new!=e:
      c.execute('PRAGMA defer_foreign_keys=ON');c.execute('UPDATE users SET email=?,name=?,verified=0,token=NULL,reset_hash=NULL,version=version+1 WHERE email=? AND admin=0',(new,name,e));c.execute('UPDATE bookings SET email=? WHERE email=?',(new,e))
     else:c.execute('UPDATE users SET name=? WHERE email=? AND admin=0',(name,e))
    elif a=='delete':
     if c.execute('SELECT 1 FROM bookings WHERE email=?',(e,)).fetchone():raise ValueError('Compte avec historique : suspendre plutôt que supprimer.')
     c.execute('DELETE FROM users WHERE email=? AND admin=0',(e,))
    else:abort(400)
   if a=='temporary':return page('<div class="card"><h2>Mot de passe temporaire</h2><p>{{pw}}</p><p>Transmets-le en privé après vérification de l’identité. Il ne sera plus affiché.</p><a href="/admin/accounts">Retour</a></div>',pw=pw)
   flash('Modification enregistrée.')
  except (ValueError,sqlite3.IntegrityError):flash('Modification impossible : adresse invalide, déjà utilisée ou compte avec historique.')
  return redirect('/admin/accounts')
 q=request.args.get('q','')
 with db() as c:rows=c.execute('SELECT email,name,verified,suspended FROM users WHERE admin=0 AND (name LIKE ? OR email LIKE ?) ORDER BY name',('%'+q+'%','%'+q+'%')).fetchall()
 return page('''<h2>Comptes élèves</h2><a href="/admin">Retour</a><form method="get"><input name="q" value="{{q}}" placeholder="Rechercher"><button>Rechercher</button></form>{% for r in rows %}<div class="card"><h3>{{r.name}}</h3><p>{{r.email}} · {{'Vérifié' if r.verified else 'Non vérifié'}} · {{'Suspendu' if r.suspended else 'Actif'}}</p><form method="post">TOKEN<input type="hidden" name="email" value="{{r.email}}"><label>Nom</label><input name="name" value="{{r.name}}" required><label>Adresse scolaire</label><input type="email" name="new_email" value="{{r.email}}" required><button name="action" value="edit">Modifier</button> <button name="action" value="manual" onclick="return confirm('Identité scolaire vérifiée en personne ?')">Vérifier manuellement</button> <button name="action" value="verify">Renvoyer vérification</button> <button name="action" value="reset">Envoyer lien de réinitialisation</button> <button name="action" value="temporary" onclick="return confirm('Réinitialiser le mot de passe ?')">Mot de passe temporaire</button> <button name="action" value="suspend">Suspendre / réactiver</button> <button name="action" value="delete" onclick="return confirm('Supprimer ce compte sans historique ?')">Supprimer</button></form></div>{% else %}<p>Aucun compte.</p>{% endfor %}''',rows=rows,q=q)
@app.route('/admin/emails',methods=['GET','POST'])
def emails():
 u=require(True)
 if request.method=='POST':flash('Test envoyé.' if mail(u['email'],'Test Tutor Exponentiel','Le service de notification fonctionne.') else 'Échec : vérifier SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD et SMTP_FROM.');return redirect('/admin/emails')
 with db() as c:rows=c.execute('SELECT * FROM email_log ORDER BY id DESC LIMIT 100').fetchall()
 return page('''<h2>Notifications</h2><a href="/admin">Retour</a><p>SMTP : {{'configuré' if configured else 'non configuré'}}</p><form method="post">TOKEN<button>Envoyer un test à mon adresse</button></form>{% for r in rows %}<div class="card">{{r.created}} · {{r.recipient}}<p>{{r.subject}} · {{'Accepté par SMTP' if r.success else 'Échec'}}</p></div>{% endfor %}''',rows=rows,configured=all(os.getenv(x) for x in ('SMTP_HOST','SMTP_USER','SMTP_PASSWORD','SMTP_FROM')))
@app.post('/admin/slot/<int:id>')
def manage_slot(id):
 require(True);a=request.form.get('action');rows=[]
 with db() as c:
  c.execute('BEGIN IMMEDIATE');s=c.execute('SELECT s.*,t.email AS tutor_email FROM slots s JOIN tutors t ON t.id=s.tutor WHERE s.id=?',(id,)).fetchone()
  if not s:abort(404)
  if a=='delete':
   if c.execute('SELECT 1 FROM bookings WHERE slot=?',(id,)).fetchone():flash('Historique existant : annule la séance pour le conserver.');return redirect('/admin')
   c.execute('DELETE FROM slots WHERE id=?',(id,));flash('Séance supprimée.')
  elif a=='cancel':
   rows=c.execute("SELECT email FROM bookings WHERE slot=? AND status='confirmed'",(id,)).fetchall();c.execute("UPDATE bookings SET status='cancelled' WHERE slot=? AND status='confirmed'",(id,));c.execute('UPDATE slots SET active=0 WHERE id=?',(id,));flash('Séance annulée et fermée.')
  else:abort(400)
 if a=='cancel':
  results=[mail(r['email'],'Séance annulée',s['day']+' '+s['time']) for r in rows];results.append(mail(s['tutor_email'],'Séance annulée',s['day']+' '+s['time']))
  if not all(results):flash('Certaines notifications ont échoué. Consulte les notifications.')
 return redirect('/admin')
if __name__=='__main__':app.run()
