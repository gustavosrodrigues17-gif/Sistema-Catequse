from flask import Flask, render_template, request, redirect, session, flash
from database import conectar, criar_tabelas

app = Flask(__name__)
app.secret_key = "123456"

criar_tabelas()

# 🔐 CRIAR ADMIN AUTOMÁTICO
def criar_admin():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM usuario WHERE email=%s",
        ('admin@gmail.com',)
    )

    if not cursor.fetchone():
        cursor.execute("""
            INSERT INTO usuario (nome,email,senha,tipo)
            VALUES (%s,%s,%s,%s)
        """, ('Admin', 'admin@gmail.com', '123', 'admin'))

    conn.commit()
    conn.close()

criar_admin()


# 🏠 HOME
@app.route('/')
def home():
    if "usuario_id" not in session:
        return redirect('/login')

    if session["tipo"] == "admin":
        return redirect('/admin')

    return redirect('/catequista')


# 🔑 LOGIN
@app.route('/login')
def login():
    return render_template('login.html')


@app.route('/autenticar', methods=['POST'])
def autenticar():
    email = request.form.get('email').strip()
    senha = request.form.get('senha').strip()

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, nome, tipo
        FROM usuario
        WHERE email=%s AND senha=%s
    """, (email, senha))

    usuario = cursor.fetchone()

    conn.close()

    if usuario:
        session['usuario_id'] = usuario[0]
        session['usuario_nome'] = usuario[1]
        session['tipo'] = usuario[2]

        if usuario[2] == "admin":
            return redirect('/admin')
        else:
            return redirect('/catequista')

    flash("Login inválido")
    return redirect('/login')


# 🚪 LOGOUT
@app.route('/deslogar')
def deslogar():
    session.clear()
    return redirect('/login')


# 👑 ADMIN
@app.route('/admin')
def admin():
    if session.get("tipo") != "admin":
        return redirect('/login')

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id,nome
        FROM usuario
        WHERE tipo='catequista'
    """)
    catequistas = cursor.fetchall()

    cursor.execute("""
        SELECT id,nome
        FROM turma
    """)
    turmas = cursor.fetchall()

    cursor.execute("""
        SELECT id,nome,turma_id
        FROM crianca
    """)
    criancas = cursor.fetchall()

    conn.close()

    return render_template(
        'admin.html',
        catequistas=catequistas,
        turmas=turmas,
        criancas=criancas
    )


# ➕ CADASTRAR CATEQUISTA
@app.route('/cadastrar_catequista', methods=['POST'])
def cadastrar_catequista():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO usuario (nome,email,senha,tipo)
        VALUES (%s,%s,%s,'catequista')
    """, (
        request.form['nome'],
        request.form['email'],
        request.form['senha']
    ))

    conn.commit()
    conn.close()

    return redirect('/admin')


@app.route('/cadastrar_turma', methods=['POST'])
def cadastrar_turma():

    nome = request.form.get('nome')
    catequistas = request.form.getlist('catequista_id')

    conn = conectar()
    cursor = conn.cursor()

    # CRIA TURMA
    cursor.execute("""
        INSERT INTO turma (nome)
        VALUES (%s)
        RETURNING id
    """, (nome,))

    turma_id = cursor.fetchone()[0]

    # ATRIBUI CATEQUISTAS
    for catequista_id in catequistas:

        cursor.execute("""
            INSERT INTO turma_catequista
            (turma_id, catequista_id)
            VALUES (%s,%s)
        """, (turma_id, catequista_id))

    conn.commit()
    conn.close()

    return redirect('/admin')


# ➕ CADASTRAR CRIANÇA
@app.route('/cadastrar_crianca', methods=['POST'])
def cadastrar_crianca():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO crianca (nome,turma_id)
        VALUES (%s,%s)
    """, (
        request.form['nome'],
        request.form['turma_id']
    ))

    conn.commit()
    conn.close()

    return redirect('/admin')


# 👩‍🏫 CATEQUISTA
@app.route('/catequista')
def catequista():

    usuario_id = session['usuario_id']

    conn = conectar()
    cursor = conn.cursor()

    # PEGAR NOME DA CATEQUISTA
    cursor.execute("""
        SELECT nome
        FROM usuario
        WHERE id=%s
    """, (usuario_id,))

    catequista_nome = cursor.fetchone()[0]

    # PEGAR TURMAS DA CATEQUISTA
    cursor.execute("""
        SELECT turma.id, turma.nome
        FROM turma
        INNER JOIN turma_catequista
        ON turma.id = turma_catequista.turma_id
        WHERE turma_catequista.catequista_id=%s
        ORDER BY turma.nome
    """, (usuario_id,))

    turmas = cursor.fetchall()

    turma_id = request.args.get('turma')

    criancas = []

    # SE SELECIONOU TURMA
    if turma_id:

        cursor.execute("""
            SELECT id, nome
            FROM crianca
            WHERE turma_id=%s
            ORDER BY nome
        """, (turma_id,))

        resultado = cursor.fetchall()

        for c in resultado:

            criancas.append({
                "id": c[0],
                "nome": c[1]
            })

    conn.close()

    return render_template(
        'catequista.html',
        catequista_nome=catequista_nome,
        turmas=turmas,
        criancas=criancas,
        turma_selecionada=turma_id
    )

# 📌 REGISTRAR PRESENÇA
@app.route('/registrar_presenca', methods=['POST'])
def registrar_presenca():
    data = request.form.get('data')
    usuario_id = session['usuario_id']

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id
        FROM turma
        WHERE catequista_id=%s
    """, (usuario_id,))

    turma = cursor.fetchone()

    cursor.execute("""
        SELECT id
        FROM crianca
        WHERE turma_id=%s
    """, (turma[0],))

    criancas = cursor.fetchall()

    for c in criancas:
        crianca_id = c[0]

        status = request.form.get(f"status_{crianca_id}")
        justificativa = request.form.get(f"justificativa_{crianca_id}")

        if status:
            cursor.execute("""
                INSERT INTO presenca (crianca_id,data,status,justificativa)
                VALUES (%s,%s,%s,%s)
            """, (
                crianca_id,
                data,
                status,
                justificativa
            ))

    conn.commit()
    conn.close()

    return redirect('/catequista')


@app.route('/relatorio', methods=['GET', 'POST'])
def relatorio():

    if session.get("tipo") != "admin":
        return redirect('/login')

    conn = conectar()
    cursor = conn.cursor()

    relatorio_turmas = []

    if request.method == 'POST':

        mes = request.form.get('mes')

        # PEGAR TODAS AS TURMAS
        cursor.execute("""
            SELECT id, nome
            FROM turma
            ORDER BY nome
        """)

        turmas = cursor.fetchall()

        # LOOP NAS TURMAS
        for turma in turmas:

            turma_id = turma[0]
            turma_nome = turma[1]

            cursor.execute("""
                SELECT id, nome
                FROM crianca
                WHERE turma_id=%s
                ORDER BY nome
            """, (turma_id,))

            criancas = cursor.fetchall()

            dados_criancas = []

            for c in criancas:

                cursor.execute("""
                    SELECT status, justificativa
                    FROM presenca
                    WHERE crianca_id=%s
                    AND TO_CHAR(data, 'YYYY-MM')=%s
                """, (c[0], mes))

                registros = cursor.fetchall()

                presencas = 0
                faltas = 0
                justificativas = []

                for r in registros:

                    if r[0] == "Presente":
                        presencas += 1

                    else:
                        faltas += 1

                        if r[1]:
                            justificativas.append(r[1])

                total = presencas + faltas

                freq = round(
                    (presencas / total) * 100,
                    1
                ) if total > 0 else 0

                dados_criancas.append({
                    "nome": c[1],
                    "presencas": presencas,
                    "faltas": faltas,
                    "frequencia": freq,
                    "justificativas":
                        " | ".join(justificativas)
                        if justificativas else "-"
                })

            relatorio_turmas.append({
                "turma": turma_nome,
                "dados": dados_criancas
            })

    conn.close()

    return render_template(
        'relatorio.html',
        relatorio_turmas=relatorio_turmas
    )


# ✏️ EDITAR CRIANÇA
@app.route('/editar_crianca/<int:id>', methods=['GET', 'POST'])
def editar_crianca(id):

    if session.get("tipo") != "admin":
        return redirect('/login')

    conn = conectar()
    cursor = conn.cursor()

    if request.method == 'POST':

        cursor.execute("""
            UPDATE crianca
            SET nome=%s, turma_id=%s
            WHERE id=%s
        """, (
            request.form['nome'],
            request.form['turma_id'],
            id
        ))

        conn.commit()
        conn.close()

        return redirect('/admin')

    cursor.execute("""
        SELECT *
        FROM crianca
        WHERE id=%s
    """, (id,))

    crianca = cursor.fetchone()

    cursor.execute("""
        SELECT id, nome
        FROM turma
    """)

    turmas = cursor.fetchall()

    conn.close()

    return render_template(
        'editar_crianca.html',
        crianca=crianca,
        turmas=turmas
    )


# ❌ EXCLUIR CRIANÇA
@app.route('/excluir_crianca/<int:id>')
def excluir_crianca(id):

    if session.get("tipo") != "admin":
        return redirect('/login')

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM presenca
        WHERE crianca_id=%s
    """, (id,))

    cursor.execute("""
        DELETE FROM crianca
        WHERE id=%s
    """, (id,))

    conn.commit()
    conn.close()

    return redirect('/admin')

# ⚙️ CONFIGURAÇÕES DA CATEQUISTA
@app.route('/configuracoes', methods=['GET', 'POST'])
def configuracoes():

    if "usuario_id" not in session:
        return redirect('/login')

    usuario_id = session['usuario_id']

    conn = conectar()
    cursor = conn.cursor()

    if request.method == 'POST':

        email = request.form.get('email')
        senha = request.form.get('senha')

        cursor.execute("""
            UPDATE usuario
            SET email=%s, senha=%s
            WHERE id=%s
        """, (
            email,
            senha,
            usuario_id
        ))

        conn.commit()

        flash("Dados atualizados com sucesso!")

    cursor.execute("""
        SELECT nome, email
        FROM usuario
        WHERE id=%s
    """, (usuario_id,))

    usuario = cursor.fetchone()

    conn.close()

    return render_template(
        'configuracoes.html',
        usuario=usuario
    )


if __name__ == '__main__':
    app.run(debug=True)