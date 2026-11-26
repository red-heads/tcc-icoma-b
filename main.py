
import os

from flask import render_template, Flask, request, jsonify
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Carrega as variáveis do arquivo .env
load_dotenv()

app = Flask(__name__)


@app.route("/")
def index():
    nome = 'icoma.com.br'
    return render_template('index.html', site=nome)


@app.route("/login")
def login():
    return render_template('login/login.html')


@app.route("/cadastro")
def cadastro():
    return render_template('login/cadastro.html')


@app.route("/dashboard")
def dashboard():
    return render_template('dashboard.html')


# =========================================================
# CONTA DO USUÁRIO
# =========================================================

@app.route("/perfil")
def perfil():
    return render_template('conta/perfil.html')


@app.route("/configuracoes")
def configuracoes():
    return render_template('conta/configuracoes.html')


@app.route("/privacidade")
def privacidade():
    return render_template('conta/privacidade.html')


# =========================================================
# FERRAMENTAS
# =========================================================

@app.route("/respiracao")
def respiracao():
    return render_template('ferramentas/respiracao.html')


@app.route("/pausa")
def pausa():
    return render_template('ferramentas/pausa.html')


@app.route("/pensamento")
def pensamento():
    return render_template('ferramentas/pensamento.html')


@app.route("/diario")
def diario():
    return render_template('ferramentas/diario.html')


@app.route("/api")
def api():
    return render_template("apoio/api.html")


@app.route("/foco")
def foco():
    return render_template("ferramentas/foco.html")


# =========================================================
# API DE INTELIGÊNCIA ARTIFICIAL
# =========================================================

@app.route("/api/chat", methods=["POST"])
def chat():
    dados = request.get_json(silent=True) or {}
    mensagem = dados.get("message", "").strip()

    if not mensagem:
        return jsonify({"error": "Digite uma mensagem."}), 400

    if len(mensagem) > 4000:
        return jsonify({"error": "Mensagem muito longa."}), 400

    chave = os.getenv("GEMINI_API_KEY")

    if not chave:
        return jsonify({
            "error": "A chave da inteligência artificial não foi configurada."
        }), 500

    try:
        client = genai.Client(api_key=chave)

        resposta = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=mensagem,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "Você é o assistente virtual do Espaço de Apoio. "
                    "Converse em português brasileiro, com linguagem "
                    "simples, acolhedora, respeitosa e natural. "
                    "Ajude o usuário a refletir e organizar seus pensamentos. "
                    "Não faça diagnósticos, não prescreva tratamentos "
                    "e não substitua profissionais de saúde. "
                    "Seja cuidadoso com assuntos emocionais e incentive "
                    "a busca de apoio de um adulto de confiança ou "
                    "profissional quando necessário."
                )
            )
        )

        return jsonify({"response": resposta.text or "Não consegui gerar uma resposta."})

    except Exception:
        app.logger.exception("Erro ao consultar o Gemini.")
        return jsonify({
            "error": "Não foi possível obter uma resposta agora. Tente novamente."
        }), 502


# =========================================================
# INICIALIZAÇÃO
# =========================================================

def main():
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )


if __name__ == "__main__":
    main()
