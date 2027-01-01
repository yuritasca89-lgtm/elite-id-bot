import discord
from discord.ext import commands
import json
import os
import time
from datetime import timedelta
from typing import Optional

# =========================================================
# ELITE ROLEPLAY - BOT DE ID, ECONOMIA, LOJA E EMPREGOS
# Mantenha ids.json: ele guarda os IDs e apelidos dos membros.
# =========================================================

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = 1559299342106365974
ROLE_ID = 1579012219348328448

# Somente estes dois cargos podem usar qualquer função administrativa.
CARGOS_ADMIN_IDS = {1582907079960567951, 1570632836698869910}

CANAL_AVISOS_ID = 1588651243872456779
CANAL_EMPREGO_ID = 1588649411330834683

ARQUIVO_IDS = "ids.json"
ARQUIVO_ECONOMIA = "elite_economia.json"
ARQUIVO_LOGO = "elite_logo.jpg"

SALDO_KIT_INICIAL = 10000
SALARIO = 2500
INTERVALO_SALARIO = 24 * 60 * 60

# Cada emprego tem um salário por pagamento de 24 horas.
# Os valores podem ser alterados pela administração neste dicionário.
SALARIOS_EMPREGOS = {
    "Diretor": 5000,
    "Médico": 4000,
    "Advogado": 3500,
    "Policial": 3200,
    "Professor": 2800,
    "Detetive": 3000,
    "Mecânico": 2600,
    "Jornalista": 2400,
    "Veterinário": 2600,
    "Banqueiro": 3800,
    "Gerente de Empresa": 3500,
    "Recepcionista de Hotel": 2000,
    "Motorista de Táxi": 2200,
    "Motorista de Ônibus": 2300,
    "Motorista de Aplicativo": 2100,
    "Entregador": 1800,
    "Funcionário de Sorveteria": 1800,
    "Funcionário de Lanchonete": 1900,
    "Pizzaiolo": 2000,
    "Vendedor": 2000,
    "Caixa de Supermercado": 1900,
    "Construtor": 2500,
    "Frentista": 1900,
    "Fazendeiro": 2100,
    "Faxineiro": 1700,
}
EMPREGOS = list(SALARIOS_EMPREGOS.keys())

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
dados_ids = {}
economia = {"membros": {}, "produtos": {}, "proximo_produto": 1}


# ------------------------- ARQUIVOS -------------------------

def carregar_json(caminho, padrao):
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
                if isinstance(dados, dict):
                    return dados
        except (json.JSONDecodeError, OSError):
            print(f"Não foi possível ler {caminho}; usando dados padrão.")
    return padrao.copy()


def salvar_ids():
    with open(ARQUIVO_IDS, "w", encoding="utf-8") as arquivo:
        json.dump(dados_ids, arquivo, indent=4, ensure_ascii=False)


def salvar_economia():
    with open(ARQUIVO_ECONOMIA, "w", encoding="utf-8") as arquivo:
        json.dump(economia, arquivo, indent=4, ensure_ascii=False)


def carregar_tudo():
    global dados_ids, economia
    dados_ids = carregar_json(
        ARQUIVO_IDS, {"ultimo_id": 0, "membros": {}}
    )
    dados_ids.setdefault("ultimo_id", 0)
    dados_ids.setdefault("membros", {})

    economia = carregar_json(
        ARQUIVO_ECONOMIA,
        {"membros": {}, "produtos": {}, "proximo_produto": 1}
    )
    economia.setdefault("membros", {})
    economia.setdefault("produtos", {})
    economia.setdefault("proximo_produto", 1)


def gerar_id(usuario_id):
    chave = str(usuario_id)
    if chave not in dados_ids["membros"]:
        dados_ids["ultimo_id"] += 1
        dados_ids["membros"][chave] = dados_ids["ultimo_id"]
        salvar_ids()
    return dados_ids["membros"][chave]


def conta(usuario_id):
    chave = str(usuario_id)
    if chave not in economia["membros"]:
        economia["membros"][chave] = {
            "saldo": 0,
            "inventario": {},
            "emprego": None,
            "ultimo_salario": 0
        }
        salvar_economia()
    membro = economia["membros"][chave]
    membro.setdefault("saldo", 0)
    membro.setdefault("inventario", {})
    membro.setdefault("emprego", None)
    membro.setdefault("ultimo_salario", 0)
    return membro


def eh_admin(interaction):
    """Acesso administrativo restrito exclusivamente aos dois cargos configurados."""
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return False
    return any(role.id in CARGOS_ADMIN_IDS for role in interaction.user.roles)


def dinheiro(valor):
    return f"R$ {valor:,.0f}".replace(",", ".")


async def atualizar_apelido(member, numero):
    try:
        await member.edit(
            nick=f"{numero:03d} | {member.name}",
            reason="Identificação ELITE RP"
        )
        return True
    except (discord.Forbidden, discord.HTTPException) as erro:
        print(f"Erro ao atualizar apelido: {erro}")
        return False


async def adicionar_cargo(member):
    cargo = member.guild.get_role(ROLE_ID)
    if cargo:
        try:
            await member.add_roles(cargo, reason="Entrada na ELITE RP")
        except (discord.Forbidden, discord.HTTPException) as erro:
            print(f"Erro ao adicionar cargo: {erro}")


async def sincronizar_cargo_emprego(member, novo_emprego):
    """Remove cargos de empregos anteriores e entrega o cargo com nome igual ao emprego."""
    cargos_emprego = [
        role for role in member.guild.roles
        if role.name in EMPREGOS
    ]
    remover = [role for role in cargos_emprego if role in member.roles]
    if remover:
        await member.remove_roles(*remover, reason="Atualização do emprego ELITE RP")
    cargo_novo = discord.utils.get(member.guild.roles, name=novo_emprego)
    if cargo_novo is None:
        # Cria automaticamente o cargo de profissão quando ainda não existe.
        cargo_novo = await member.guild.create_role(
            name=novo_emprego,
            colour=discord.Colour.gold(),
            mentionable=False,
            reason="Cargo de profissão criado pelo bot ELITE ROLEPLAY"
        )
    # O cargo do bot precisa estar acima do cargo da profissão na hierarquia.
    await member.add_roles(cargo_novo, reason=f"Emprego aprovado: {novo_emprego}")
    return True


def embed_base(titulo, descricao=None):
    embed = discord.Embed(
        title=titulo,
        description=descricao or "",
        color=discord.Color.gold()
    )
    embed.set_footer(text="ELITE ROLEPLAY • Sua cidade, seu RP")
    return embed


def anexar_logo(arquivo):
    if os.path.exists(ARQUIVO_LOGO):
        arquivo.set_image(url="attachment://elite_logo.jpg")
        return discord.File(ARQUIVO_LOGO, filename="elite_logo.jpg")
    return None


# ------------------------- LOJA -------------------------

class CadastrarProdutoModal(discord.ui.Modal, title="Cadastrar produto na loja"):
    nome = discord.ui.TextInput(
        label="Nome do produto", placeholder="Ex.: Bicicleta", max_length=50
    )
    preco = discord.ui.TextInput(
        label="Preço (somente números)", placeholder="1500", max_length=10
    )
    quantidade = discord.ui.TextInput(
        label="Quantidade que você tem", placeholder="1", max_length=5
    )
    imagem = discord.ui.TextInput(
        label="Link direto da foto (opcional)",
        placeholder="https://.../foto.png",
        required=False,
        max_length=300
    )

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message(
                "Somente a administração pode cadastrar produtos.", ephemeral=True
            )
        try:
            preco = int(str(self.preco.value))
            quantidade = int(str(self.quantidade.value))
            if preco < 1 or quantidade < 1:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message(
                "Preço e quantidade precisam ser números maiores que zero.",
                ephemeral=True
            )

        imagem = str(self.imagem.value).strip()
        if imagem and not imagem.startswith(("https://", "http://")):
            return await interaction.response.send_message(
                "O link da foto precisa começar com https:// ou http://.",
                ephemeral=True
            )

        inventario = conta(interaction.user.id)["inventario"]
        nome = str(self.nome.value).strip()
        chave = nome.casefold()
        disponivel = int(inventario.get(chave, 0))

        # A loja só pode anunciar unidades que estejam no inventário do administrador.
        if disponivel < quantidade:
            return await interaction.response.send_message(
                f"Você tem **{disponivel}** unidade(s) de **{nome}** na mochila, "
                f"mas tentou cadastrar **{quantidade}**.",
                ephemeral=True
            )

        inventario[chave] = disponivel - quantidade
        if inventario[chave] <= 0:
            inventario.pop(chave, None)

        produto_id = str(economia["proximo_produto"])
        economia["proximo_produto"] += 1
        economia["produtos"][produto_id] = {
            "nome": nome,
            "preco": preco,
            "quantidade": quantidade,
            "imagem": imagem,
            "vendedor": interaction.user.id
        }
        salvar_economia()

        await interaction.response.send_message(
            f"✅ **{nome}** foi cadastrado na loja com {quantidade} unidade(s).",
            ephemeral=True
        )


class AdicionarInventarioModal(discord.ui.Modal, title="Adicionar item à mochila"):
    nome = discord.ui.TextInput(label="Nome do item", max_length=50)
    quantidade = discord.ui.TextInput(
        label="Quantidade", placeholder="1", max_length=5
    )

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message(
                "Somente a administração pode fazer isso.", ephemeral=True
            )
        try:
            quantidade = int(str(self.quantidade.value))
            if quantidade < 1:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message(
                "Digite uma quantidade válida.", ephemeral=True
            )

        nome = str(self.nome.value).strip()
        inventario = conta(interaction.user.id)["inventario"]
        chave = nome.casefold()
        inventario[chave] = int(inventario.get(chave, 0)) + quantidade
        salvar_economia()
        await interaction.response.send_message(
            f"✅ Adicionado à sua mochila: **{nome} x{quantidade}**.",
            ephemeral=True
        )


class LojaSelect(discord.ui.Select):
    def __init__(self, produtos):
        opcoes = []
        for produto_id, produto in produtos[:25]:
            opcoes.append(discord.SelectOption(
                label=produto["nome"][:100],
                description=f'{dinheiro(produto["preco"])} • Estoque: {produto["quantidade"]}'[:100],
                value=produto_id
            ))
        super().__init__(
            placeholder="Escolha um produto para comprar...",
            min_values=1, max_values=1, options=opcoes
        )

    async def callback(self, interaction: discord.Interaction):
        produto_id = self.values[0]
        produto = economia["produtos"].get(produto_id)
        if not produto or produto["quantidade"] <= 0:
            return await interaction.response.send_message(
                "Esse produto não está mais disponível.", ephemeral=True
            )

        comprador = conta(interaction.user.id)
        preco = int(produto["preco"])
        if comprador["saldo"] < preco:
            return await interaction.response.send_message(
                f"Saldo insuficiente. Você tem {dinheiro(comprador['saldo'])}.",
                ephemeral=True
            )

        comprador["saldo"] -= preco
        chave = produto["nome"].casefold()
        comprador["inventario"][chave] = (
            int(comprador["inventario"].get(chave, 0)) + 1
        )
        produto["quantidade"] -= 1
        if produto["quantidade"] <= 0:
            economia["produtos"].pop(produto_id, None)
        salvar_economia()

        await interaction.response.send_message(
            f"✅ Compra realizada! **{produto['nome']}** foi para sua mochila.\n"
            f"Saldo restante: **{dinheiro(comprador['saldo'])}**.",
            ephemeral=True
        )


class LojaView(discord.ui.View):
    def __init__(self, produtos):
        super().__init__(timeout=180)
        if produtos:
            self.add_item(LojaSelect(produtos))


# ------------------------- MODERAÇÃO -------------------------

class PunirMembroModal(discord.ui.Modal, title="Moderação da ELITE RP"):
    usuario_id = discord.ui.TextInput(
        label="ID do membro", placeholder="Cole o ID numérico do Discord", max_length=22
    )
    acao = discord.ui.TextInput(
        label="Ação: advertir, timeout, expulsar ou banir",
        placeholder="advertir", max_length=12
    )
    motivo = discord.ui.TextInput(
        label="Motivo da punição", placeholder="Explique o motivo", max_length=300
    )
    minutos = discord.ui.TextInput(
        label="Minutos (somente para timeout)", placeholder="10", required=False, max_length=5
    )

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        try:
            uid = int(str(self.usuario_id.value).strip())
        except ValueError:
            return await interaction.response.send_message("ID inválido.", ephemeral=True)
        acao = str(self.acao.value).strip().casefold()
        motivo = str(self.motivo.value).strip() or "Sem motivo informado"
        guild = interaction.guild
        membro = guild.get_member(uid)
        if membro is None:
            try:
                membro = await guild.fetch_member(uid)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                membro = None

        try:
            if acao == "advertir":
                if membro is None:
                    return await interaction.response.send_message("Membro não encontrado no servidor.", ephemeral=True)
                canal = guild.get_channel(CANAL_AVISOS_ID)
                conta(uid)
                await interaction.response.send_message(
                    f"⚠️ Advertência registrada para {membro.mention}. Motivo: **{motivo}**.", ephemeral=True
                )
                if canal:
                    await canal.send(f"⚠️ **ADVERTÊNCIA — ELITE RP**\nMembro: {membro.mention}\nResponsável: {interaction.user.mention}\nMotivo: {motivo}")
            elif acao == "timeout":
                if membro is None:
                    return await interaction.response.send_message("Membro não encontrado.", ephemeral=True)
                duracao = int(str(self.minutos.value or "10"))
                if not 1 <= duracao <= 40320:
                    raise ValueError
                await membro.timeout(discord.utils.utcnow() + timedelta(minutes=duracao), reason=motivo)
                await interaction.response.send_message(f"⏳ {membro.mention} recebeu timeout de {duracao} minuto(s). Motivo: {motivo}", ephemeral=True)
            elif acao == "expulsar":
                if membro is None:
                    return await interaction.response.send_message("Membro não encontrado.", ephemeral=True)
                await membro.kick(reason=f"{motivo} | Aplicado por {interaction.user}")
                await interaction.response.send_message(f"👢 Membro expulso. Motivo: {motivo}", ephemeral=True)
            elif acao == "banir":
                usuario = await bot.fetch_user(uid)
                await guild.ban(usuario, reason=f"{motivo} | Aplicado por {interaction.user}", delete_message_seconds=0)
                await interaction.response.send_message(f"🔨 Usuário banido. Motivo: {motivo}", ephemeral=True)
            else:
                return await interaction.response.send_message("Ação inválida. Use advertir, timeout, expulsar ou banir.", ephemeral=True)
        except ValueError:
            await interaction.response.send_message("Duração inválida. Use de 1 a 40320 minutos para timeout.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Não tenho permissão ou o cargo do bot está abaixo do membro/cargo alvo.", ephemeral=True)
        except discord.HTTPException as erro:
            await interaction.response.send_message(f"O Discord recusou a ação: {erro}", ephemeral=True)


class AnuncioModal(discord.ui.Modal, title="Anúncio da cidade"):
    titulo = discord.ui.TextInput(label="Título", max_length=100)
    mensagem = discord.ui.TextInput(label="Mensagem", style=discord.TextStyle.paragraph, max_length=1800)

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        canal = interaction.guild.get_channel(CANAL_AVISOS_ID)
        if canal is None:
            return await interaction.response.send_message("Canal de avisos não encontrado. Confira CANAL_AVISOS_ID.", ephemeral=True)
        embed = embed_base(f"📢 {self.titulo.value}", self.mensagem.value)
        await canal.send(embed=embed)
        await interaction.response.send_message("✅ Anúncio enviado no canal configurado.", ephemeral=True)


# ------------------------- PAINEL ADMIN -------------------------

class PainelAdminView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=900)

    async def interaction_check(self, interaction):
        if not eh_admin(interaction):
            await interaction.response.send_message(
                "⛔ Esse painel é exclusivo da administração.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Adicionar item à mochila", emoji="🎒",
                       style=discord.ButtonStyle.primary, row=0)
    async def adicionar_item(self, interaction, button):
        await interaction.response.send_modal(AdicionarInventarioModal())

    @discord.ui.button(label="Cadastrar produto", emoji="🛒",
                       style=discord.ButtonStyle.success, row=0)
    async def cadastrar(self, interaction, button):
        await interaction.response.send_message(
            "🛒 Para cadastrar com foto da galeria, use **/cadastrar-produto**. "
            "Preencha nome, preço, quantidade e anexe a imagem no campo Foto. "
            "Não precisa copiar link!",
            ephemeral=True
        )

    @discord.ui.button(label="Ver estoque", emoji="📦",
                       style=discord.ButtonStyle.secondary, row=1)
    async def estoque(self, interaction, button):
        linhas = []
        for produto in economia["produtos"].values():
            linhas.append(
                f'• **{produto["nome"]}** — {dinheiro(produto["preco"])} '
                f'— {produto["quantidade"]} unidade(s)'
            )
        texto = "\n".join(linhas) if linhas else "A loja está sem produtos."
        await interaction.response.send_message(
            embed=embed_base("📦 Estoque da loja", texto), ephemeral=True
        )

    @discord.ui.button(label="Resumo do servidor", emoji="📊",
                       style=discord.ButtonStyle.secondary, row=1)
    async def resumo(self, interaction, button):
        membros = len(economia["membros"])
        produtos = len(economia["produtos"])
        total = sum(int(c.get("saldo", 0)) for c in economia["membros"].values())
        embed = embed_base("📊 Administração ELITE ROLEPLAY")
        embed.add_field(name="Contas registradas", value=str(membros))
        embed.add_field(name="Produtos disponíveis", value=str(produtos))
        embed.add_field(name="Dinheiro em circulação", value=dinheiro(total))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Punir membro", emoji="🛡️",
                       style=discord.ButtonStyle.danger, row=2)
    async def punir(self, interaction, button):
        await interaction.response.send_modal(PunirMembroModal())

    @discord.ui.button(label="Enviar anúncio", emoji="📢",
                       style=discord.ButtonStyle.primary, row=3)
    async def anunciar(self, interaction, button):
        await interaction.response.send_modal(AnuncioModal())

    @discord.ui.button(label="Ver empregos e salários", emoji="💼",
                       style=discord.ButtonStyle.secondary, row=3)
    async def ver_empregos(self, interaction, button):
        linhas = [f"• **{nome}** — {dinheiro(valor)} / 24h" for nome, valor in SALARIOS_EMPREGOS.items()]
        await interaction.response.send_message(embed=embed_base("💼 Empregos e salários", "\n".join(linhas)), ephemeral=True)

    @discord.ui.button(label="Resetar economia", emoji="🔄",
                       style=discord.ButtonStyle.danger, row=2)
    async def resetar(self, interaction, button):
        await interaction.response.send_message(
            "⚠️ Confirma o reset da economia? IDs e apelidos não serão alterados.",
            view=ConfirmarResetView(), ephemeral=True
        )


class ConfirmarResetView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="Confirmar reset", style=discord.ButtonStyle.danger)
    async def confirmar(self, interaction, button):
        if not eh_admin(interaction):
            return await interaction.response.send_message(
                "Somente a administração.", ephemeral=True
            )

        economia["membros"] = {}
        economia["produtos"] = {}
        economia["proximo_produto"] = 1

        # Todos os membros recebem o kit; ids.json não é tocado.
        guild = interaction.guild
        # Busca a lista completa de membros para entregar o kit a todos.
        async for member in guild.fetch_members(limit=None):
            if not member.bot:
                economia["membros"][str(member.id)] = {
                    "saldo": SALDO_KIT_INICIAL,
                    "inventario": {
                        "celular": 1,
                        "carteira": 1,
                        "documento": 1
                    },
                    "emprego": None,
                    "ultimo_salario": 0
                }

        salvar_economia()
        await interaction.response.edit_message(
            content=f"✅ Economia reiniciada. Os membros receberam "
                    f"o kit de {dinheiro(SALDO_KIT_INICIAL)}. "
                    f"IDs e apelidos foram preservados.",
            view=None
        )

        canal = guild.get_channel(CANAL_AVISOS_ID)
        if canal:
            await canal.send(
                "🔄 **RESET GERAL DA ECONOMIA — ELITE ROLEPLAY**\n"
                f"Todos os membros receberam o kit inicial de "
                f"**{dinheiro(SALDO_KIT_INICIAL)}** e os itens básicos.\n"
                "Os IDs e apelidos foram mantidos."
            )

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction, button):
        await interaction.response.edit_message(
            content="Reset cancelado.", view=None
        )


# ------------------------- EMPREGOS -------------------------

class AprovarEmpregoView(discord.ui.View):
    def __init__(self, usuario_id, emprego):
        super().__init__(timeout=7 * 24 * 60 * 60)
        self.usuario_id = usuario_id
        self.emprego = emprego

    async def interaction_check(self, interaction):
        if not eh_admin(interaction):
            await interaction.response.send_message(
                "Somente a administração pode avaliar solicitações.",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Aprovar", emoji="✅",
                       style=discord.ButtonStyle.success)
    async def aprovar(self, interaction, button):
        membro = conta(self.usuario_id)
        membro["emprego"] = self.emprego
        salvar_economia()
        pessoa = interaction.guild.get_member(self.usuario_id)
        if pessoa is None:
            try:
                pessoa = await interaction.guild.fetch_member(self.usuario_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pessoa = None
        cargo_ok = False
        if pessoa is not None:
            try:
                cargo_ok = await sincronizar_cargo_emprego(pessoa, self.emprego)
            except (discord.Forbidden, discord.HTTPException) as erro:
                print(f"Erro ao atribuir cargo de emprego: {erro}")
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"✅ Solicitação aprovada por {interaction.user.mention}.",
            view=self
        )
        aviso_cargo = ("Cargo do Discord entregue automaticamente." if cargo_ok else
                       f"⚠️ Não consegui entregar o cargo **{self.emprego}**. Confira se o bot tem Gerenciar Cargos e se o cargo dele está acima do cargo da profissão.")
        await interaction.followup.send(
            f"Emprego **{self.emprego}** atribuído ao membro <@{self.usuario_id}>.\n{aviso_cargo}"
        )

    @discord.ui.button(label="Recusar", emoji="❌",
                       style=discord.ButtonStyle.danger)
    async def recusar(self, interaction, button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"❌ Solicitação recusada por {interaction.user.mention}.",
            view=self
        )


class EmpregoSelect(discord.ui.Select):
    def __init__(self):
        opcoes = [
            discord.SelectOption(label=emprego, value=emprego)
            for emprego in EMPREGOS
        ]
        super().__init__(
            placeholder="Selecione o emprego desejado...",
            min_values=1, max_values=1, options=opcoes
        )

    async def callback(self, interaction):
        emprego = self.values[0]
        canal = interaction.guild.get_channel(CANAL_EMPREGO_ID)
        if canal is None:
            return await interaction.response.send_message(
                "Não encontrei o canal de solicitações. Confira o ID configurado.",
                ephemeral=True
            )

        embed = embed_base(
            "📋 Nova solicitação de emprego",
            f"**Membro:** {interaction.user.mention}\n"
            f"**Emprego solicitado:** {emprego}\n"
            f"**ID Discord:** `{interaction.user.id}`"
        )
        await canal.send(
            embed=embed,
            view=AprovarEmpregoView(interaction.user.id, emprego)
        )
        await interaction.response.send_message(
            f"✅ Sua solicitação para **{emprego}** foi enviada à administração.",
            ephemeral=True
        )


class EmpregoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(EmpregoSelect())


# ------------------------- EVENTOS -------------------------

@bot.event
async def on_ready():
    try:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
        print(f"ELITE ROLEPLAY online: {bot.user}")
        print("Comandos sincronizados.")
    except Exception as erro:
        print(f"Erro ao sincronizar comandos: {erro}")


@bot.event
async def on_member_join(member):
    if member.guild.id != GUILD_ID:
        return
    numero = gerar_id(member.id)
    await atualizar_apelido(member, numero)
    await adicionar_cargo(member)
    conta(member.id)


# ------------------------- COMANDOS -------------------------

@bot.tree.command(name="pedir-id", description="Receber seu ID da ELITE RP")
async def pedir_id(interaction: discord.Interaction):
    if interaction.guild_id != GUILD_ID:
        return await interaction.response.send_message(
            "Use este comando dentro da ELITE RP.", ephemeral=True
        )
    numero = gerar_id(interaction.user.id)
    sucesso = await atualizar_apelido(interaction.user, numero)
    mensagem = (
        f"🪪 **IDENTIFICAÇÃO ELITE RP**\n"
        f"👤 Membro: {interaction.user.mention}\n"
        f"🔢 ID: **{numero:03d}**"
    )
    mensagem += (
        f"\n✅ Apelido atualizado."
        if sucesso else
        "\n⚠️ Não consegui alterar o apelido. Confira as permissões do bot."
    )
    await interaction.response.send_message(mensagem)


@bot.tree.command(name="saldo", description="Consultar seu saldo")
async def saldo(interaction):
    membro = conta(interaction.user.id)
    await interaction.response.send_message(
        f"💵 {interaction.user.mention}, seu saldo é **{dinheiro(membro['saldo'])}**.",
        ephemeral=True
    )


@bot.tree.command(name="inventario", description="Ver sua mochila virtual")
async def inventario(interaction):
    itens = conta(interaction.user.id)["inventario"]
    texto = "\n".join(
        f"• **{nome.title()}** x{quantidade}"
        for nome, quantidade in itens.items() if quantidade > 0
    ) or "Sua mochila está vazia."
    await interaction.response.send_message(
        embed=embed_base("🎒 Sua mochila", texto), ephemeral=True
    )


@bot.tree.command(name="pedir-salario", description="Receber o salário do seu emprego (24h)")
async def pedir_salario(interaction):
    membro = conta(interaction.user.id)
    if not membro["emprego"]:
        return await interaction.response.send_message(
            "Você ainda não tem um emprego aprovado.", ephemeral=True
        )
    agora = int(time.time())
    falta = INTERVALO_SALARIO - (agora - int(membro["ultimo_salario"]))
    if falta > 0:
        horas = falta // 3600
        minutos = (falta % 3600) // 60
        return await interaction.response.send_message(
            f"⏳ Você poderá pedir novamente em **{horas}h {minutos}min**.",
            ephemeral=True
        )
    valor_salario = SALARIOS_EMPREGOS.get(membro["emprego"])
    if valor_salario is None:
        return await interaction.response.send_message(
            "Seu emprego não tem um salário configurado. Fale com a administração.",
            ephemeral=True
        )
    membro["saldo"] += valor_salario
    membro["ultimo_salario"] = agora
    salvar_economia()
    await interaction.response.send_message(
        f"💵 Você recebeu **{dinheiro(valor_salario)}** pelo emprego "
        f"**{membro['emprego']}**!\n"
        f"⏳ Próximo pagamento disponível em 24 horas.\n"
        f"💳 Saldo atual: **{dinheiro(membro['saldo'])}**."
    )


@bot.tree.command(name="loja", description="Abrir a loja da ELITE ROLEPLAY")
async def loja(interaction):
    produtos = [
        (pid, produto) for pid, produto in economia["produtos"].items()
        if int(produto.get("quantidade", 0)) > 0
    ]
    embed = embed_base(
        "🛒 LOJA ELITE ROLEPLAY",
        "Escolha um produto no menu abaixo para comprar.\n"
        "Os itens comprados vão direto para sua mochila."
    )
    if produtos:
        for pid, produto in produtos[:10]:
            embed.add_field(
                name=produto["nome"],
                value=f'{dinheiro(produto["preco"])} • Estoque: {produto["quantidade"]}',
                inline=True
            )
        primeiro_com_imagem = next(
            (p for _, p in produtos if p.get("imagem")), None
        )
        if primeiro_com_imagem:
            embed.set_image(url=primeiro_com_imagem["imagem"])
        await interaction.response.send_message(
            embed=embed, view=LojaView(produtos), ephemeral=True
        )
    else:
        await interaction.response.send_message(
            embed=embed_base("🛒 LOJA ELITE ROLEPLAY", "A loja está sem produtos no momento."),
            ephemeral=True
        )


@bot.tree.command(name="cadastrar-produto", description="Admin: cadastrar produto com foto da galeria")
@discord.app_commands.describe(
    nome="Nome do produto", preco="Preço em reais", quantidade="Unidades disponíveis",
    foto="Escolha uma imagem da galeria do celular (opcional)"
)
async def cadastrar_produto(
    interaction: discord.Interaction,
    nome: str,
    preco: int,
    quantidade: int,
    foto: Optional[discord.Attachment] = None
):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode cadastrar produtos.", ephemeral=True)
    nome = nome.strip()
    if not nome or preco < 1 or quantidade < 1:
        return await interaction.response.send_message("Nome, preço e quantidade precisam ser válidos.", ephemeral=True)
    if foto and not (foto.content_type or "").startswith("image/"):
        return await interaction.response.send_message("Anexe um arquivo de imagem válido.", ephemeral=True)
    inventario = conta(interaction.user.id)["inventario"]
    chave = nome.casefold()
    disponivel = int(inventario.get(chave, 0))
    if disponivel < quantidade:
        return await interaction.response.send_message(
            f"Você tem **{disponivel}** unidade(s) de **{nome}** na mochila, mas tentou cadastrar **{quantidade}**.",
            ephemeral=True
        )
    imagem_url = foto.url if foto else ""
    inventario[chave] = disponivel - quantidade
    if inventario[chave] <= 0:
        inventario.pop(chave, None)
    produto_id = str(economia["proximo_produto"])
    economia["proximo_produto"] += 1
    economia["produtos"][produto_id] = {
        "nome": nome, "preco": preco, "quantidade": quantidade,
        "imagem": imagem_url, "vendedor": interaction.user.id
    }
    salvar_economia()
    embed = embed_base("✅ PRODUTO CADASTRADO", f"**{nome}**\nPreço: {dinheiro(preco)}\nEstoque: {quantidade}")
    if imagem_url:
        embed.set_image(url=imagem_url)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="solicitar-emprego", description="Solicitar um emprego na cidade")
async def solicitar_emprego(interaction):
    await interaction.response.send_message(
        embed=embed_base(
            "📋 SOLICITAÇÃO DE EMPREGO",
            "Escolha o emprego desejado. Sua solicitação será enviada à administração."
        ),
        view=EmpregoView(),
        ephemeral=True
    )


@bot.tree.command(name="empregos", description="Ver todos os empregos e seus salários")
async def empregos(interaction: discord.Interaction):
    linhas = []
    for nome, valor in SALARIOS_EMPREGOS.items():
        linhas.append(f"• **{nome}** — {dinheiro(valor)} / 24h")
    embed = embed_base(
        "💼 EMPREGOS DA ELITE ROLEPLAY",
        "Escolha seu emprego com `/solicitar-emprego`. "
        "O salário pode ser solicitado a cada 24 horas com `/pedir-salario`.\n\n"
        + "\n".join(linhas)
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="painel-admin", description="Abrir painel administrativo")
async def painel_admin(interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message(
            "⛔ Você não tem permissão para abrir o painel.", ephemeral=True
        )
    embed = discord.Embed(
        title="👑 CENTRAL ADMINISTRATIVA",
        description=(
            "**ELITE ROLEPLAY**  •  Controle da cidade\\n"
            "━━━━━━━━━━━━━━━━━━━━\\n"
            "Selecione uma ferramenta abaixo para administrar o servidor."
        ),
        colour=discord.Colour.from_rgb(30, 36, 58)
    )
    embed.add_field(
        name="🎒  INVENTÁRIO E LOJA",
        value=(
            "Adicionar itens à mochila\\n"
            "Cadastrar produtos com foto da galeria\\n"
            "Consultar o estoque disponível"
        ),
        inline=True
    )
    embed.add_field(
        name="👥  MEMBROS E MODERAÇÃO",
        value=(
            "Advertir, aplicar timeout, expulsar ou banir\\n"
            "Enviar comunicados oficiais"
        ),
        inline=True
    )
    embed.add_field(
        name="💼  ECONOMIA E EMPREGOS",
        value=(
            "Consultar salários por profissão\\n"
            "Ver resumo financeiro do servidor\\n"
            "Resetar a economia sem alterar os IDs"
        ),
        inline=False
    )
    embed.add_field(
        name="🔐  ACESSO RESTRITO",
        value="Somente os dois cargos administrativos configurados podem usar os botões.",
        inline=False
    )
    embed.set_footer(text="ELITE ROLEPLAY • CENTRAL DE CONTROLE")
    arquivo = anexar_logo(embed)
    if arquivo:
        await interaction.response.send_message(
            embed=embed, view=PainelAdminView(), file=arquivo, ephemeral=True
        )
    else:
        await interaction.response.send_message(
            embed=embed, view=PainelAdminView(), ephemeral=True
        )


@bot.tree.command(name="adicionar-dinheiro", description="Admin: adicionar dinheiro a um membro")
@discord.app_commands.describe(membro="Membro que receberá", valor="Valor em dinheiro")
async def adicionar_dinheiro(interaction, membro: discord.Member, valor: int):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    if valor <= 0:
        return await interaction.response.send_message("Valor inválido.", ephemeral=True)
    conta(membro.id)["saldo"] += valor
    salvar_economia()
    await interaction.response.send_message(
        f"✅ Adicionado {dinheiro(valor)} para {membro.mention}."
    )


@bot.tree.command(name="definir-emprego", description="Admin: definir emprego de um membro")
@discord.app_commands.describe(membro="Membro", emprego="Nome do emprego")
async def definir_emprego(interaction, membro: discord.Member, emprego: str):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    if emprego not in EMPREGOS:
        return await interaction.response.send_message(
            "Emprego inválido. Use um destes: " + ", ".join(EMPREGOS),
            ephemeral=True
        )
    conta(membro.id)["emprego"] = emprego
    salvar_economia()
    try:
        cargo_ok = await sincronizar_cargo_emprego(membro, emprego)
    except (discord.Forbidden, discord.HTTPException) as erro:
        print(f"Erro ao sincronizar cargo: {erro}")
        cargo_ok = False
    status = "Cargo correspondente entregue." if cargo_ok else f"⚠️ Não consegui entregar o cargo **{emprego}**. Confira a permissão Gerenciar Cargos e a hierarquia do bot."
    await interaction.response.send_message(
        f"✅ {membro.mention} agora trabalha como **{emprego}**.\n{status}"
    )


# ------------------------- INICIALIZAÇÃO -------------------------

carregar_tudo()

if not TOKEN:
    raise RuntimeError("Configure a variável DISCORD_TOKEN no FadeHost.")

bot.run(TOKEN)
