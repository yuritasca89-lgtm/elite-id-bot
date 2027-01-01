
import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import time

# CONFIGURAÇÕES
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = 1559299342106365974
ROLE_ID = 1579012219348328448

IDS_FILE = "ids.json"
ECONOMIA_FILE = "elite_economia.json"
COOLDOWN_SALARIO = 24 * 60 * 60

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


# =====================================
# SISTEMA DE IDENTIFICAÇÃO
# =====================================

def carregar_ids():
    if os.path.exists(IDS_FILE):
        try:
            with open(IDS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            data.setdefault("membros", {})
            data.setdefault(
                "ultimo_id",
                max(data["membros"].values(), default=0)
            )
            return data
        except (json.JSONDecodeError, AttributeError):
            pass

    return {"ultimo_id": 0, "membros": {}}


dados_ids = carregar_ids()


def salvar_ids():
    with open(IDS_FILE, "w", encoding="utf-8") as f:
        json.dump(dados_ids, f, indent=4, ensure_ascii=False)


def gerar_id(usuario_id):
    chave = str(usuario_id)

    if chave not in dados_ids["membros"]:
        dados_ids["ultimo_id"] += 1
        dados_ids["membros"][chave] = dados_ids["ultimo_id"]
        salvar_ids()

    return dados_ids["membros"][chave]


async def atualizar_apelido(member, numero):
    try:
        await member.edit(
            nick=f"{numero:03d} | {member.name}",
            reason="Identificação ELITE RP"
        )
        return True
    except discord.HTTPException:
        return False


async def adicionar_cargo(member):
    cargo = member.guild.get_role(ROLE_ID)
    if cargo:
        try:
            await member.add_roles(cargo)
        except discord.HTTPException:
            pass


# =====================================
# SISTEMA DE ECONOMIA
# =====================================

def carregar_economia():
    if os.path.exists(ECONOMIA_FILE):
        try:
            with open(ECONOMIA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            data.setdefault("usuarios", {})
            data.setdefault("produtos", {})
            return data
        except (json.JSONDecodeError, AttributeError):
            pass

    return {"usuarios": {}, "produtos": {}}


economia = carregar_economia()


def salvar_economia():
    with open(ECONOMIA_FILE, "w", encoding="utf-8") as f:
        json.dump(economia, f, indent=4, ensure_ascii=False)


def conta(usuario_id):
    chave = str(usuario_id)

    if chave not in economia["usuarios"]:
        economia["usuarios"][chave] = {
            "saldo": 0,
            "poupanca": 0,
            "emprego": None,
            "salario": 0,
            "ultimo_salario": 0,
            "kit_recebido": False,
            "inventario": []
        }
        salvar_economia()

    return economia["usuarios"][chave]


def dinheiro(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# =====================================
# INICIALIZAÇÃO
# =====================================

@bot.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    bot.tree.copy_global_to(guild=guild)
    await bot.tree.sync(guild=guild)

    print(f"ELITE ROLEPLAY online: {bot.user}")
    print("Comandos sincronizados!")


@bot.event
async def on_member_join(member):
    if member.guild.id != GUILD_ID:
        return

    numero = gerar_id(member.id)
    await atualizar_apelido(member, numero)
    await adicionar_cargo(member)


# =====================================
# IDENTIFICAÇÃO
# =====================================

@bot.tree.command(name="pedir-id", description="Receber seu ID da ELITE RP")
async def pedir_id(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=False)

    if interaction.guild_id != GUILD_ID:
        await interaction.followup.send("Use no servidor ELITE RP.")
        return

    numero = gerar_id(interaction.user.id)
    sucesso = False

    if isinstance(interaction.user, discord.Member):
        sucesso = await atualizar_apelido(interaction.user, numero)

    mensagem = (
        f"🪪 **IDENTIFICAÇÃO ELITE RP**\n"
        f"👤 Membro: {interaction.user.mention}\n"
        f"🔢 ID: **{numero:03d}**"
    )

    if sucesso:
        mensagem += "\n✅ Apelido atualizado!"
    else:
        mensagem += "\n⚠️ Não consegui atualizar o apelido."

    await interaction.followup.send(mensagem)


# =====================================
# SALDO E POUPANÇA
# =====================================

@bot.tree.command(name="saldo", description="Consultar seu dinheiro")
async def saldo(interaction: discord.Interaction):
    c = conta(interaction.user.id)

    embed = discord.Embed(
        title="💰 CARTEIRA ELITE RP",
        color=discord.Color.gold()
    )
    embed.add_field(name="Dinheiro disponível", value=dinheiro(c["saldo"]))
    embed.add_field(name="Poupança", value=dinheiro(c["poupanca"]))
    embed.add_field(
        name="Total",
        value=dinheiro(c["saldo"] + c["poupanca"]),
        inline=False
    )

    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="depositar", description="Guardar dinheiro na poupança")
@app_commands.describe(valor="Valor que deseja guardar")
async def depositar(interaction: discord.Interaction, valor: int):
    c = conta(interaction.user.id)

    if valor <= 0 or valor > c["saldo"]:
        await interaction.response.send_message(
            "❌ Valor inválido ou saldo insuficiente.",
            ephemeral=True
        )
        return

    c["saldo"] -= valor
    c["poupanca"] += valor
    salvar_economia()

    await interaction.response.send_message(
        f"🏦 Você guardou **{dinheiro(valor)}** na poupança."
    )


@bot.tree.command(name="sacar", description="Retirar dinheiro da poupança")
@app_commands.describe(valor="Valor que deseja retirar")
async def sacar(interaction: discord.Interaction, valor: int):
    c = conta(interaction.user.id)

    if valor <= 0 or valor > c["poupanca"]:
        await interaction.response.send_message(
            "❌ Valor inválido ou poupança insuficiente.",
            ephemeral=True
        )
        return

    c["poupanca"] -= valor
    c["saldo"] += valor
    salvar_economia()

    await interaction.response.send_message(
        f"💵 Você retirou **{dinheiro(valor)}** da poupança."
    )


@bot.tree.command(name="transferir", description="Enviar dinheiro para outro membro")
@app_commands.describe(membro="Quem vai receber", valor="Valor da transferência")
async def transferir(
    interaction: discord.Interaction,
    membro: discord.Member,
    valor: int
):
    if membro.bot or membro.id == interaction.user.id:
        await interaction.response.send_message(
            "❌ Escolha outro membro.",
            ephemeral=True
        )
        return

    origem = conta(interaction.user.id)
    destino = conta(membro.id)

    if valor <= 0 or valor > origem["saldo"]:
        await interaction.response.send_message(
            "❌ Saldo insuficiente ou valor inválido.",
            ephemeral=True
        )
        return

    origem["saldo"] -= valor
    destino["saldo"] += valor
    salvar_economia()

    await interaction.response.send_message(
        f"💸 {interaction.user.mention} enviou "
        f"**{dinheiro(valor)}** para {membro.mention}."
    )


# =====================================
# EMPREGOS E SALÁRIOS
# =====================================

@bot.tree.command(name="pedir-salario", description="Receber seu salário")
async def pedir_salario(interaction: discord.Interaction):
    c = conta(interaction.user.id)

    if not c["emprego"] or c["salario"] <= 0:
        await interaction.response.send_message(
            "❌ Você ainda não possui um emprego registrado.",
            ephemeral=True
        )
        return

    agora = int(time.time())
    ultimo = c["ultimo_salario"]
    restante = COOLDOWN_SALARIO - (agora - ultimo)

    if restante > 0:
        horas = restante // 3600
        minutos = (restante % 3600) // 60

        await interaction.response.send_message(
            f"⏳ Você já recebeu seu salário!\n"
            f"Tente novamente em **{horas}h {minutos}min**.",
            ephemeral=True
        )
        return

    c["saldo"] += c["salario"]
    c["ultimo_salario"] = agora
    salvar_economia()

    await interaction.response.send_message(
        f"💼 **PAGAMENTO RECEBIDO!**\n"
        f"Emprego: **{c['emprego']}**\n"
        f"Salário: **{dinheiro(c['salario'])}**\n"
        f"Próximo pagamento disponível em 24 horas."
    )


# =====================================
# KIT INICIAL
# =====================================

@bot.tree.command(name="kit-inicial", description="Resgatar seu kit inicial")
async def kit_inicial(interaction: discord.Interaction):
    c = conta(interaction.user.id)

    if c["kit_recebido"]:
        await interaction.response.send_message(
            "❌ Você já resgatou seu kit inicial.",
            ephemeral=True
        )
        return

    c["saldo"] += 10000
    c["inventario"].extend([
        "Pistola (item virtual de RP)",
        "Fusca (veículo de RP)"
    ])
    c["kit_recebido"] = True
    salvar_economia()

    await interaction.response.send_message(
        f"🎁 **KIT INICIAL RESGATADO!**\n"
        f"💵 Dinheiro: **R$ 10.000**\n"
        f"🎒 Item virtual: Pistola de RP\n"
        f"🚗 Veículo de RP: Fusca\n"
        f"Bem-vindo à ELITE ROLEPLAY!"
    )


# =====================================
# INVENTÁRIO
# =====================================

@bot.tree.command(name="inventario", description="Ver seus itens")
async def inventario(interaction: discord.Interaction):
    c = conta(interaction.user.id)

    itens = c["inventario"]

    if not itens:
        texto = "Seu inventário está vazio."
    else:
        texto = "\n".join(f"• {item}" for item in itens)

    embed = discord.Embed(
        title="🎒 INVENTÁRIO ELITE RP",
        description=texto,
        color=discord.Color.blue()
    )

    await interaction.response.send_message(embed=embed)


# =====================================
# LOJA COM BOTÕES
# =====================================

class LojaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)

        produtos = list(economia["produtos"].items())[:25]

        for produto_id, produto in produtos:
            botao = discord.ui.Button(
                label=f"Comprar: {produto['nome']}"[:80],
                style=discord.ButtonStyle.success
            )

            async def comprar(interaction, pid=produto_id):
                c = conta(interaction.user.id)
                item = economia["produtos"].get(pid)

                if not item:
                    await interaction.response.send_message(
                        "Produto não encontrado.",
                        ephemeral=True
                    )
                    return

                preco = item["preco"]

                if c["saldo"] < preco:
                    await interaction.response.send_message(
                        "❌ Você não tem dinheiro suficiente.",
                        ephemeral=True
                    )
                    return

                c["saldo"] -= preco
                c["inventario"].append(item["recompensa"])
                salvar_economia()

                await interaction.response.send_message(
                    f"✅ Compra realizada!\n"
                    f"Produto: **{item['nome']}**\n"
                    f"Valor: **{dinheiro(preco)}**\n"
                    f"Recompensa: **{item['recompensa']}**",
                    ephemeral=True
                )

            botao.callback = comprar
            self.add_item(botao)


@bot.tree.command(name="loja", description="Abrir a loja da cidade")
async def loja(interaction: discord.Interaction):
    produtos = economia["produtos"]

    if not produtos:
        await interaction.response.send_message(
            "🛒 A loja ainda não possui produtos.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="🛒 LOJA ELITE ROLEPLAY",
        description="Escolha um produto e clique em comprar.",
        color=discord.Color.gold()
    )

    for produto in list(produtos.values())[:25]:
        embed.add_field(
            name=produto["nome"],
            value=(
                f"{produto['descricao']}\n"
                f"Preço: **{dinheiro(produto['preco'])}**"
            ),
            inline=False
        )

    await interaction.response.send_message(
        embed=embed,
        view=LojaView()
    )


# =====================================
# PAINEL ADMINISTRATIVO
# =====================================

@bot.tree.command(name="definir-emprego", description="Definir emprego de um membro")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    membro="Membro que receberá o emprego",
    emprego="Nome do emprego",
    salario="Valor recebido a cada 24 horas"
)
async def definir_emprego(
    interaction: discord.Interaction,
    membro: discord.Member,
    emprego: str,
    salario: int
):
    if salario <= 0:
        await interaction.response.send_message(
            "Salário inválido.",
            ephemeral=True
        )
        return

    c = conta(membro.id)
    c["emprego"] = emprego
    c["salario"] = salario
    salvar_economia()

    await interaction.response.send_message(
        f"✅ {membro.mention} agora trabalha como **{emprego}**.\n"
        f"Salário: **{dinheiro(salario)} a cada 24 horas**."
    )


@bot.tree.command(name="criar-produto", description="Adicionar produto à loja")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    nome="Nome do produto",
    preco="Preço do produto",
    descricao="Descrição para a loja",
    recompensa="Item que será adicionado ao inventário"
)
async def criar_produto(
    interaction: discord.Interaction,
    nome: str,
    preco: int,
    descricao: str,
    recompensa: str
):
    if preco <= 0:
        await interaction.response.send_message(
            "O preço precisa ser maior que zero.",
            ephemeral=True
        )
        return

    produto_id = str(max(
        [int(k) for k in economia["produtos"] if k.isdigit()],
        default=0
    ) + 1)

    economia["produtos"][produto_id] = {
        "nome": nome,
        "preco": preco,
        "descricao": descricao,
        "recompensa": recompensa
    }

    salvar_economia()

    await interaction.response.send_message(
        f"✅ Produto **{nome}** cadastrado!\n"
        f"Preço: **{dinheiro(preco)}**"
    )


@bot.tree.command(name="remover-produto", description="Remover produto da loja")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(produto_id="Número do produto cadastrado")
async def remover_produto(
    interaction: discord.Interaction,
    produto_id: str
):
    if produto_id not in economia["produtos"]:
        await interaction.response.send_message(
            "Produto não encontrado.",
            ephemeral=True
        )
        return

    nome = economia["produtos"][produto_id]["nome"]
    del economia["produtos"][produto_id]
    salvar_economia()

    await interaction.response.send_message(
        f"🗑️ Produto **{nome}** removido da loja."
    )


@bot.tree.command(name="adicionar-dinheiro", description="Adicionar dinheiro a um membro")
@app_commands.checks.has_permissions(administrator=True)
async def adicionar_dinheiro(
    interaction: discord.Interaction,
    membro: discord.Member,
    valor: int
):
    if valor <= 0:
        await interaction.response.send_message(
            "Valor inválido.",
            ephemeral=True
        )
        return

    c = conta(membro.id)
    c["saldo"] += valor
    salvar_economia()

    await interaction.response.send_message(
        f"✅ Foram adicionados **{dinheiro(valor)}** "
        f"ao saldo de {membro.mention}."
    )


@bot.tree.command(name="retirar-dinheiro", description="Retirar dinheiro de um membro")
@app_commands.checks.has_permissions(administrator=True)
async def retirar_dinheiro(
    interaction: discord.Interaction,
    membro: discord.Member,
    valor: int
):
    c = conta(membro.id)

    if valor <= 0 or valor > c["saldo"]:
        await interaction.response.send_message(
            "Valor inválido ou saldo insuficiente.",
            ephemeral=True
        )
        return

    c["saldo"] -= valor
    salvar_economia()

    await interaction.response.send_message(
        f"✅ Foram retirados **{dinheiro(valor)}** "
        f"do saldo de {membro.mention}."
    )


# =====================================
# ERROS DE PERMISSÃO
# =====================================

@definir_emprego.error
@criar_produto.error
@remover_produto.error
@adicionar_dinheiro.error
@retirar_dinheiro.error
async def erro_admin(interaction, error):
    if isinstance(error, app_commands.MissingPermissions):
        mensagem = "❌ Apenas administradores podem usar esse comando."
    else:
        print(f"Erro administrativo: {error}")
        mensagem = "Ocorreu um erro. Verifique o Console."

    if interaction.response.is_done():
        await interaction.followup.send(mensagem, ephemeral=True)
    else:
        await interaction.response.send_message(mensagem, ephemeral=True)


# =====================================
# INICIAR BOT
# =====================================

if not TOKEN:
    raise RuntimeError("Configure DISCORD_TOKEN no FadeHost!")

bot.run(TOKEN)
