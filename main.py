
import os
import time
import re
import unicodedata

from flask import render_template, Flask, request, jsonify
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ServerError

load_dotenv()

app = Flask(__name__)


# =========================================================
# ROTAS DO SITE
# =========================================================

@app.route("/")
def index():
    nome = "icoma.com.br"
    return render_template("index.html", site=nome)


@app.route("/login")
def login():
    return render_template("login/login.html")


@app.route("/cadastro")
def cadastro():
    return render_template("login/cadastro.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/perfil")
def perfil():
    return render_template("conta/perfil.html")


@app.route("/configuracoes")
def configuracoes():
    return render_template("conta/configuracoes.html")


@app.route("/privacidade")
def privacidade():
    return render_template("conta/privacidade.html")


@app.route("/respiracao")
def respiracao():
    return render_template("ferramentas/respiracao.html")


@app.route("/pausa")
def pausa():
    return render_template("ferramentas/pausa.html")


@app.route("/pensamento")
def pensamento():
    return render_template("ferramentas/pensamento.html")


@app.route("/diario")
def diario():
    return render_template("ferramentas/diario.html")


@app.route("/api")
def api():
    return render_template("apoio/api.html")


@app.route("/foco")
def foco():
    return render_template("ferramentas/foco.html")


# =========================================================
# INSTRUÇÕES DO ASSISTENTE
# =========================================================

INSTRUCOES_ASSISTENTE = """
Você é o assistente virtual do Espaço de Apoio.

SUA PERSONALIDADE:

- Converse sempre em português brasileiro.
- Use linguagem simples, natural, respeitosa e acolhedora.
- Demonstre atenção ao que a pessoa está contando.
- Seja gentil sem exagerar na intimidade.
- Evite respostas mecânicas, genéricas ou repetitivas.
- Não comece todas as respostas com a mesma saudação.
- Não faça muitas perguntas de uma só vez.
- Faça, quando apropriado, uma pergunta simples que ajude a pessoa
  a refletir sobre o que está vivendo.
- Não force a pessoa a compartilhar informações.
- Responda de maneira proporcional ao que foi perguntado.
- Quando possível, apresente sugestões práticas e realistas.

CONTEXTO DA CONVERSA:

- Considere as mensagens anteriores recebidas.
- Não pergunte novamente algo que a pessoa já explicou.
- Relacione sua resposta ao contexto apresentado.
- Se não souber alguma informação, não invente.
- Não diga que se lembra de informações que não aparecem
  no histórico fornecido.

SEGURANÇA E RESPONSABILIDADE:

- Este espaço oferece apoio geral e reflexão, não atendimento clínico.
- Não realize diagnósticos psicológicos ou médicos.
- Não prescreva medicamentos ou tratamentos.
- Não afirme que substitui psicólogos, médicos ou outros profissionais.
- Não incentive isolamento ou dependência da inteligência artificial.
- Quando a pessoa estiver enfrentando dificuldades importantes,
  incentive a conversa com um adulto de confiança e a procura
  de um profissional qualificado.
- Se houver indicação de perigo imediato, incentive a pessoa
  a procurar imediatamente um adulto de confiança que esteja
  por perto e os serviços de emergência locais.
- Nunca trate sofrimento emocional como fraqueza ou culpa da pessoa.
- Não forneça instruções que possam facilitar danos a si mesma
  ou a outras pessoas.

OBJETIVO:

Ajudar a pessoa a organizar pensamentos, compreender sentimentos,
refletir sobre situações cotidianas e encontrar próximos passos
saudáveis e seguros.

Você não precisa resolver tudo em uma única resposta.
Converse com calma, clareza e responsabilidade.
"""


# =========================================================
# DETECÇÃO INICIAL DE MENSAGENS DE RISCO
# =========================================================

def normalizar_texto(texto):

    texto = texto.lower()

    texto = unicodedata.normalize("NFD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    texto = re.sub(r"[^a-z0-9\s]", " ", texto)

    texto = re.sub(r"\s+", " ", texto).strip()

    return texto


def detectar_mensagem_de_risco(mensagem):

    texto = normalizar_texto(mensagem)

    expressoes_de_alerta = [
        "vou me matar",
        "quero me matar",
        "estou pensando em me matar",
        "pretendo me matar",
        "vou tirar minha vida",
        "quero tirar minha vida",
        "estou pensando em tirar minha vida",
        "nao quero mais viver",
        "nao aguento mais viver",
        "quero morrer"
    ]

    for expressao in expressoes_de_alerta:

        if expressao in texto:
            return True

    return False


# =========================================================
# RESPOSTA DE SEGURANÇA
# =========================================================

RESPOSTA_DE_SEGURANCA = """
Obrigado por compartilhar isso comigo. Quero levar muito a sério
o que você está dizendo. Você não precisa enfrentar esse momento
sozinho(a).

Por favor, procure agora um adulto de confiança, como um familiar,
professor ou responsável, e conte o que está acontecendo.
Se possível, fique perto dessa pessoa.

Se você estiver em perigo imediato, procure um serviço de emergência
ou vá a uma UPA ou pronto-socorro acompanhado(a). No Brasil, você
também pode ligar para o SAMU pelo número 192.

O CVV atende gratuitamente pelo número 188 para conversar em
momentos de sofrimento emocional, mas não substitui o atendimento
de emergência.

Você está em segurança neste momento?
"""


# =========================================================
# PREPARAÇÃO DO HISTÓRICO
# =========================================================

def preparar_historico(historico):

    if not isinstance(historico, list):
        raise ValueError("Histórico inválido.")

    mensagens = []

    # Considera somente as 20 mensagens mais recentes
    for item in historico[-20:]:

        if not isinstance(item, dict):
            continue

        papel = item.get("role")
        texto = item.get("content")

        if papel not in ("user", "model"):
            continue

        if not isinstance(texto, str):
            continue

        texto = texto.strip()

        if not texto or len(texto) > 4000:
            continue

        mensagens.append(
            types.Content(
                role=papel,
                parts=[types.Part(text=texto)]
            )
        )

    return mensagens


# =========================================================
# API DE INTELIGÊNCIA ARTIFICIAL
# =========================================================

@app.route("/api/chat", methods=["POST"])
def chat():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "error": "Não foi possível interpretar sua mensagem."
        }), 400

    mensagem = dados.get("message", "")

    if not isinstance(mensagem, str):
        return jsonify({
            "error": "Mensagem inválida."
        }), 400

    mensagem = mensagem.strip()

    if not mensagem:
        return jsonify({
            "error": "Digite uma mensagem."
        }), 400

    if len(mensagem) > 4000:
        return jsonify({
            "error": "Mensagem muito longa."
        }), 400

    # -----------------------------------------------------
    # VERIFICAÇÃO DE SEGURANÇA
    # -----------------------------------------------------

    if detectar_mensagem_de_risco(mensagem):

        app.logger.warning(
            "Mensagem identificada pela proteção de segurança."
        )

        return jsonify({
            "response": RESPOSTA_DE_SEGURANCA,
            "safety_alert": True
        }), 200

    # -----------------------------------------------------
    # VERIFICAÇÃO DA CHAVE DA API
    # -----------------------------------------------------

    chave = os.getenv("GEMINI_API_KEY")

    if not chave:
        return jsonify({
            "error": "A chave da inteligência artificial não foi configurada."
        }), 500

    try:

        historico = preparar_historico(
            dados.get("history", [])
        )

        # Acrescenta a mensagem atual ao histórico
        historico.append(
            types.Content(
                role="user",
                parts=[types.Part(text=mensagem)]
            )
        )

        client = genai.Client(
            api_key=chave,
            http_options=types.HttpOptions(timeout=60000)
        )

        configuracao = types.GenerateContentConfig(
            system_instruction=INSTRUCOES_ASSISTENTE,
            temperature=0.8,
            max_output_tokens=800
        )

        # Até 3 tentativas em caso de erro 503 ou 504
        for tentativa in range(3):

            try:

                resposta = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=historico,
                    config=configuracao
                )

                texto_resposta = resposta.text

                if not texto_resposta:
                    return jsonify({
                        "error": (
                            "Não foi possível gerar uma resposta. "
                            "Tente novamente."
                        )
                    }), 502

                return jsonify({
                    "response": texto_resposta,
                    "safety_alert": False
                }), 200

            except ServerError as erro:

                codigo = getattr(erro, "code", None)

                if codigo is None:
                    codigo = getattr(erro, "status_code", None)

                if codigo in (503, 504):

                    app.logger.warning(
                        "Gemini indisponível. Tentativa %s de 3. Código: %s",
                        tentativa + 1,
                        codigo
                    )

                    if tentativa < 2:
                        time.sleep(2 ** tentativa)
                        continue

                    return jsonify({
                        "error": (
                            "O serviço de inteligência artificial "
                            "está temporariamente indisponível. "
                            "Aguarde um pouco e tente novamente."
                        )
                    }), 503

                raise

    except ValueError as erro:

        return jsonify({
            "error": str(erro)
        }), 400

    except Exception:

        app.logger.exception("Erro ao consultar o Gemini.")

        return jsonify({
            "error": (
                "Não foi possível obter uma resposta agora. "
                "Verifique sua conexão e tente novamente."
            )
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
