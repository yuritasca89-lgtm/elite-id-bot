import discord
from discord.ext import commands, tasks
import json
import os
import time
from datetime import timedelta, datetime
from zoneinfo import ZoneInfo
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
# Estes cargos podem aprovar/recusar solicitações de emprego, sem acesso ao painel admin.
CARGOS_STAFF_EMPREGO_IDS = {1588967833252008059, 1588968065259798559}

CANAL_AVISOS_ID = 1578242932308320427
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
    # Governo e serviços públicos
    "Diretor": 8000,
    "PRF": 7000,
    "Policial": 5000,
    "Detetive": 10000,
    "Médico": 6000,
    "Advogado": 5500,
    "Professor": 3500,
    "Bombeiro": 4500,
    # Empresas e serviços
    "Banqueiro": 5000,
    "Gerente de Empresa": 4500,
    "Mecânico": 3500,
    "Guincho": 3200,
    "Jornalista": 3200,
    "Veterinário": 3500,
    "Recepcionista de Hotel": 2600,
    "Motorista de Táxi": 2800,
    "Motorista de Ônibus": 3000,
    "Motorista de Aplicativo": 2700,
    "Entregador": 2300,
    "Funcionário de Sorveteria": 2300,
    "Funcionário de Lanchonete": 2400,
    "Pizzaiolo": 2600,
    "Vendedor": 2600,
    "Caixa de Supermercado": 2400,
    "Construtor": 3200,
    "Frentista": 2400,
    "Fazendeiro": 2700,
    "Faxineiro": 2200,
    # Profissões fictícias de roleplay
    "Agiota (RP)": 3000,
    "Traficante (RP)": 3200,
    "Vendedor de Armas (RP)": 3300,
}
EMPREGOS = list(SALARIOS_EMPREGOS.keys())
EMPREGOS_PUBLICOS = ["Diretor", "PRF", "Policial", "Médico", "Advogado", "Professor", "Detetive", "Bombeiro"]
EMPREGOS_PRIVADOS = [nome for nome in EMPREGOS if nome not in EMPREGOS_PUBLICOS]

# Limite de vagas simultâneas por profissão. Ajuste os números conforme a cidade.
LIMITE_VAGAS_EMPREGOS = {
    "Diretor": 1, "PRF": 10, "Policial": 12, "Médico": 10,
    "Advogado": 8, "Professor": 8, "Detetive": 6, "Bombeiro": 8,
    "Banqueiro": 5, "Gerente de Empresa": 5, "Mecânico": 8,
    "Guincho": 8, "Jornalista": 5, "Veterinário": 5,
    "Recepcionista de Hotel": 6, "Motorista de Táxi": 8,
    "Motorista de Ônibus": 8, "Motorista de Aplicativo": 10,
    "Entregador": 10, "Funcionário de Sorveteria": 6,
    "Funcionário de Lanchonete": 8, "Pizzaiolo": 5, "Vendedor": 8,
    "Caixa de Supermercado": 8, "Construtor": 8, "Frentista": 6,
    "Fazendeiro": 8, "Faxineiro": 8, "Agiota (RP)": 5,
    "Traficante (RP)": 6, "Vendedor de Armas (RP)": 5,
}

def vagas_ocupadas(emprego):
    return sum(1 for membro in economia.get("membros", {}).values()
               if membro.get("emprego") == emprego)

def vagas_disponiveis(emprego):
    return max(0, LIMITE_VAGAS_EMPREGOS.get(emprego, 8) - vagas_ocupadas(emprego))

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
    economia.setdefault("veiculos", {})
    economia.setdefault("casas", {})
    economia.setdefault("anuncios", {})
    economia.setdefault("proximo_anuncio", 1)
    economia.setdefault("olx_anuncios", {})
    economia.setdefault("proximo_olx", 1)
    economia.setdefault("config_empregos", {})
    economia.setdefault("imposto", {"valor": 0, "ultima_cobranca": ""})
    economia["imposto"].setdefault("valor", 0)
    economia["imposto"].setdefault("ultima_cobranca", "")
    for nome, config in economia["config_empregos"].items():
        if nome in SALARIOS_EMPREGOS and isinstance(config, dict):
            SALARIOS_EMPREGOS[nome] = max(0, int(config.get("salario", SALARIOS_EMPREGOS[nome])))
            LIMITE_VAGAS_EMPREGOS[nome] = max(1, int(config.get("vagas", LIMITE_VAGAS_EMPREGOS.get(nome, 8))))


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
            "ultimo_salario": 0,
            "garagem": [],
            "imoveis": []
        }
        salvar_economia()
    membro = economia["membros"][chave]
    membro.setdefault("saldo", 0)
    membro.setdefault("inventario", {})
    membro.setdefault("emprego", None)
    membro.setdefault("ultimo_salario", 0)
    membro.setdefault("garagem", [])
    membro.setdefault("imoveis", [])
    return membro


def eh_admin(interaction):
    """Acesso administrativo restrito exclusivamente aos dois cargos configurados."""
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return False
    return any(role.id in CARGOS_ADMIN_IDS for role in interaction.user.roles)


def pode_aprovar_emprego(interaction):
    if eh_admin(interaction):
        return True
    return bool(
        interaction.guild
        and isinstance(interaction.user, discord.Member)
        and any(role.id in CARGOS_STAFF_EMPREGO_IDS for role in interaction.user.roles)
    )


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
        vendedor_id = int(produto.get("vendedor", 0) or 0)
        if vendedor_id == interaction.user.id:
            return await interaction.response.send_message(
                "Você não pode comprar seu próprio anúncio.", ephemeral=True
            )
        if comprador["saldo"] < preco:
            return await interaction.response.send_message(
                f"Saldo insuficiente. Você tem {dinheiro(comprador['saldo'])}.",
                ephemeral=True
            )

        # Transferência: debita o comprador e credita o vendedor do produto.
        comprador["saldo"] -= preco
        if vendedor_id:
            vendedor = conta(vendedor_id)
            vendedor["saldo"] += preco
        chave = produto["nome"].casefold()
        comprador["inventario"][chave] = (
            int(comprador["inventario"].get(chave, 0)) + 1
        )
        produto["quantidade"] -= 1
        if produto["quantidade"] <= 0:
            economia["produtos"].pop(produto_id, None)
        salvar_economia()

        mensagem_vendedor = (
            f"\n💰 O vendedor recebeu **{dinheiro(preco)}**."
            if vendedor_id else ""
        )
        await interaction.response.send_message(
            f"✅ Compra realizada! **{produto['nome']}** foi para sua mochila.\n"
            f"Saldo restante: **{dinheiro(comprador['saldo'])}**."
            f"{mensagem_vendedor}",
            ephemeral=True
        )
        if vendedor_id:
            try:
                usuario_vendedor = interaction.client.get_user(vendedor_id)
                if usuario_vendedor:
                    await usuario_vendedor.send(
                        f"💰 Você recebeu **{dinheiro(preco)}** pela venda de **{produto['nome']}** na Loja ELITE ROLEPLAY."
                    )
            except discord.Forbidden:
                pass


class LojaView(discord.ui.View):
    def __init__(self, produtos):
        super().__init__(timeout=180)
        if produtos:
            self.add_item(LojaSelect(produtos))



# ------------------------- LOJAS DE CARROS E CASAS -------------------------

class CatalogoSelect(discord.ui.Select):
    def __init__(self, tipo):
        self.tipo = tipo
        catalogo = economia["veiculos" if tipo == "carro" else "casas"]
        opcoes = []
        for item_id, item in list(catalogo.items())[:25]:
            if int(item.get("estoque", 0)) > 0:
                opcoes.append(discord.SelectOption(
                    label=item["nome"][:100],
                    description=f'{dinheiro(int(item["preco"]))} • Estoque: {item["estoque"]}'[:100],
                    value=item_id
                ))
        super().__init__(
            placeholder="Escolha um veículo..." if tipo == "carro" else "Escolha um imóvel...",
            min_values=1, max_values=1, options=opcoes
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            "Confira a compra e confirme se deseja continuar.",
            view=ConfirmarCompraView(self.tipo, self.values[0]), ephemeral=True
        )


class CatalogoView(discord.ui.View):
    def __init__(self, tipo):
        super().__init__(timeout=180)
        self.add_item(CatalogoSelect(tipo))


class ConfirmarCompraView(discord.ui.View):
    def __init__(self, tipo, item_id):
        super().__init__(timeout=120)
        self.tipo = tipo
        self.item_id = item_id

    @discord.ui.button(label="Confirmar compra", emoji="✅", style=discord.ButtonStyle.success)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        chave_catalogo = "veiculos" if self.tipo == "carro" else "casas"
        item = economia[chave_catalogo].get(self.item_id)
        if not item or int(item.get("estoque", 0)) < 1:
            return await interaction.response.edit_message(content="Esse item não está mais disponível.", view=None)
        comprador = conta(interaction.user.id)
        preco = int(item["preco"])
        if int(comprador["saldo"]) < preco:
            return await interaction.response.send_message(
                f"Saldo insuficiente. Seu saldo é {dinheiro(comprador['saldo'])}.", ephemeral=True
            )
        comprador["saldo"] -= preco
        campo = "garagem" if self.tipo == "carro" else "imoveis"
        comprador[campo].append({"nome": item["nome"], "preco": preco, "comprado_em": int(time.time())})
        item["estoque"] -= 1
        if item["estoque"] <= 0:
            economia[chave_catalogo].pop(self.item_id, None)
        salvar_economia()
        destino = "sua garagem" if self.tipo == "carro" else "seus imóveis"
        await interaction.response.edit_message(
            content=f"🎉 Compra confirmada! **{item['nome']}** foi registrado em {destino}.\n"
                    f"Valor: **{dinheiro(preco)}**\nSaldo restante: **{dinheiro(comprador['saldo'])}**.",
            view=None
        )

    @discord.ui.button(label="Cancelar", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Compra cancelada.", view=None)


class PainelLojaView(discord.ui.View):
    def __init__(self, tipo):
        super().__init__(timeout=None)
        self.tipo = tipo

    @discord.ui.button(label="Ver catálogo", emoji="🛍️", style=discord.ButtonStyle.success,
                       custom_id="elite:catalogo:carros")
    async def ver_catalogo(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.tipo == "carro":
            catalogo = economia["veiculos"]
            titulo = "🚘 CATÁLOGO DE VEÍCULOS"
        else:
            catalogo = economia["casas"]
            titulo = "🏡 CATÁLOGO DE IMÓVEIS"
        disponiveis = [(k, v) for k, v in catalogo.items() if int(v.get("estoque", 0)) > 0]
        if not disponiveis:
            return await interaction.response.send_message("Não há itens disponíveis no momento.", ephemeral=True)
        embed = embed_base(titulo, "Selecione um item abaixo para ver a confirmação da compra.")
        for _, item in disponiveis[:10]:
            embed.add_field(name=item["nome"], value=f"{dinheiro(int(item['preco']))} • Estoque: {item['estoque']}", inline=True)
        imagem = next((v.get("imagem") for _, v in disponiveis if v.get("imagem")), None)
        if imagem:
            embed.set_image(url=imagem)
        await interaction.response.send_message(embed=embed, view=CatalogoView(self.tipo), ephemeral=True)


class PainelCarrosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(PainelLojaBotao("carro"))


class PainelCasasView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(PainelLojaBotao("casa"))


class PainelLojaBotao(discord.ui.Button):
    def __init__(self, tipo):
        self.tipo = tipo
        super().__init__(label="Ver carros disponíveis" if tipo == "carro" else "Ver casas disponíveis",
                         emoji="🚘" if tipo == "carro" else "🏡",
                         style=discord.ButtonStyle.success,
                         custom_id=f"elite:catalogo:{tipo}")

    async def callback(self, interaction: discord.Interaction):
        catalogo = economia["veiculos" if self.tipo == "carro" else "casas"]
        disponiveis = [(k, v) for k, v in catalogo.items() if int(v.get("estoque", 0)) > 0]
        if not disponiveis:
            return await interaction.response.send_message("A loja está sem itens disponíveis no momento.", ephemeral=True)
        titulo = "🚘 CONCESSIONÁRIA CITY ELITE" if self.tipo == "carro" else "🏡 IMOBILIÁRIA CITY ELITE"
        embed = embed_base(titulo, "Escolha um item no menu. A compra só acontece depois da sua confirmação.")
        for _, item in disponiveis[:10]:
            embed.add_field(name=item["nome"], value=f"{dinheiro(int(item['preco']))} • Estoque: {item['estoque']}", inline=True)
        imagem = next((v.get("imagem") for _, v in disponiveis if v.get("imagem")), None)
        if imagem:
            embed.set_image(url=imagem)
        await interaction.response.send_message(embed=embed, view=CatalogoView(self.tipo), ephemeral=True)


class AprovarAnuncioView(discord.ui.View):
    def __init__(self, anuncio_id):
        super().__init__(timeout=7 * 24 * 60 * 60)
        self.anuncio_id = anuncio_id

    @discord.ui.button(label="Aprovar anúncio", emoji="✅", style=discord.ButtonStyle.success)
    async def aprovar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Somente os dois cargos administrativos podem aprovar anúncios.", ephemeral=True)
        anuncio = economia["anuncios"].get(self.anuncio_id)
        if not anuncio or anuncio.get("status") != "pendente":
            return await interaction.response.send_message("Este anúncio já foi analisado ou não existe.", ephemeral=True)
        anuncio["status"] = "aprovado"
        anuncio["canal_id"] = interaction.channel_id
        salvar_economia()
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content=f"✅ Anúncio de **{anuncio['nome']}** aprovado por {interaction.user.mention}.", view=self)
        await interaction.followup.send("O anúncio já está disponível no comando `/mercado`.", ephemeral=True)

    @discord.ui.button(label="Recusar anúncio", emoji="❌", style=discord.ButtonStyle.danger)
    async def recusar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        anuncio = economia["anuncios"].get(self.anuncio_id)
        if anuncio:
            anuncio["status"] = "recusado"
            salvar_economia()
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content=f"❌ Anúncio recusado por {interaction.user.mention}.", view=self)


class MercadoSelect(discord.ui.Select):
    def __init__(self, anuncios):
        opcoes = [discord.SelectOption(
            label=f"{a['nome']}"[:100],
            description=f"{dinheiro(int(a['preco']))} • {a['tipo']}"[:100],
            value=aid
        ) for aid, a in anuncios[:25]]
        super().__init__(placeholder="Escolha um anúncio de membro...", min_values=1, max_values=1, options=opcoes)

    async def callback(self, interaction: discord.Interaction):
        anuncio = economia["anuncios"].get(self.values[0])
        if not anuncio or anuncio.get("status") != "aprovado":
            return await interaction.response.send_message("Esse anúncio não está disponível.", ephemeral=True)
        if int(anuncio["vendedor"]) == interaction.user.id:
            return await interaction.response.send_message("Você não pode comprar seu próprio anúncio.", ephemeral=True)
        await interaction.response.send_message(
            f"Confirmar compra de **{anuncio['nome']}** por **{dinheiro(int(anuncio['preco']))}**?",
            view=ConfirmarMercadoView(self.values[0]), ephemeral=True
        )


class MercadoView(discord.ui.View):
    def __init__(self, anuncios):
        super().__init__(timeout=180)
        self.add_item(MercadoSelect(anuncios))


class ConfirmarMercadoView(discord.ui.View):
    def __init__(self, anuncio_id):
        super().__init__(timeout=120)
        self.anuncio_id = anuncio_id

    @discord.ui.button(label="Confirmar compra", emoji="✅", style=discord.ButtonStyle.success)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        anuncio = economia["anuncios"].get(self.anuncio_id)
        if not anuncio or anuncio.get("status") != "aprovado":
            return await interaction.response.edit_message(content="Anúncio indisponível.", view=None)
        comprador = conta(interaction.user.id)
        preco = int(anuncio["preco"])
        if comprador["saldo"] < preco:
            return await interaction.response.send_message(f"Saldo insuficiente. Seu saldo: {dinheiro(comprador['saldo'])}.", ephemeral=True)
        vendedor = conta(int(anuncio["vendedor"]))
        tipo = anuncio["tipo"]
        campo = "garagem" if tipo == "carro" else "imoveis"
        item_vendedor = next((x for x in vendedor[campo] if x.get("nome") == anuncio["nome"]), None)
        if not item_vendedor:
            anuncio["status"] = "cancelado"
            salvar_economia()
            return await interaction.response.edit_message(content="O vendedor não possui mais esse item. Anúncio cancelado.", view=None)
        vendedor[campo].remove(item_vendedor)
        comprador[campo].append({"nome": anuncio["nome"], "preco": preco, "comprado_em": int(time.time())})
        comprador["saldo"] -= preco
        vendedor["saldo"] += preco
        anuncio["status"] = "vendido"
        salvar_economia()
        await interaction.response.edit_message(
            content=f"✅ Compra concluída! **{anuncio['nome']}** foi transferido para seu cadastro.\n"
                    f"Pagamento de {dinheiro(preco)} enviado ao vendedor.", view=None
        )

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Compra cancelada.", view=None)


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

    def __init__(self, mencao="@everyone"):
        super().__init__()
        self.mencao = mencao if mencao in ("@here", "@everyone") else "@everyone"

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        canal = interaction.guild.get_channel(CANAL_AVISOS_ID)
        if canal is None:
            return await interaction.response.send_message("Canal de avisos não encontrado. Confira CANAL_AVISOS_ID.", ephemeral=True)
        embed = embed_base(f"📢 {self.titulo.value}", self.mensagem.value)
        await canal.send(
            content=self.mencao,
            embed=embed,
            allowed_mentions=discord.AllowedMentions(everyone=True, users=True, roles=False)
        )
        await interaction.response.send_message(
            f"✅ Anúncio enviado em {canal.mention} com **{self.mencao}**.", ephemeral=True
        )


class EscolherMencaoAvisoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=90)

    async def interaction_check(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            await interaction.response.send_message("Somente a administração pode enviar avisos.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="@everyone — todos", style=discord.ButtonStyle.danger)
    async def everyone(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AnuncioModal("@everyone"))

    @discord.ui.button(label="@here — online/disponíveis", style=discord.ButtonStyle.primary)
    async def here(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AnuncioModal("@here"))


# ------------------------- BANCO E OLX DOS MEMBROS -------------------------

class TransferenciaModal(discord.ui.Modal, title="Transferência bancária"):
    destinatario = discord.ui.TextInput(
        label="ID do Discord de quem vai receber", placeholder="Ex.: 123456789012345678", max_length=22
    )
    valor = discord.ui.TextInput(label="Valor em R$", placeholder="Ex.: 500", max_length=12)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            destino_id = int(self.destinatario.value.strip())
            valor = int(self.valor.value.strip())
        except ValueError:
            return await interaction.response.send_message("Informe um ID e um valor numérico válidos.", ephemeral=True)
        if destino_id == interaction.user.id:
            return await interaction.response.send_message("Você não pode transferir dinheiro para si mesmo.", ephemeral=True)
        if valor <= 0:
            return await interaction.response.send_message("O valor precisa ser maior que zero.", ephemeral=True)
        remetente = conta(interaction.user.id)
        if int(remetente.get("saldo", 0)) < valor:
            return await interaction.response.send_message(
                f"Saldo insuficiente. Seu saldo é {dinheiro(int(remetente.get('saldo', 0)))}.", ephemeral=True
            )
        guild = interaction.guild
        membro_destino = guild.get_member(destino_id) if guild else None
        if membro_destino is None:
            try:
                membro_destino = await guild.fetch_member(destino_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException, AttributeError):
                membro_destino = None
        if membro_destino is None:
            return await interaction.response.send_message("Não encontrei esse membro neste servidor.", ephemeral=True)
        destinatario = conta(destino_id)
        remetente["saldo"] -= valor
        destinatario["saldo"] += valor
        salvar_economia()
        await interaction.response.send_message(
            f"✅ Transferência concluída! Você enviou **{dinheiro(valor)}** para {membro_destino.mention}.\n"
            f"Saldo restante: **{dinheiro(remetente['saldo'])}**.", ephemeral=True
        )
        try:
            await membro_destino.send(f"🏦 Você recebeu uma transferência de **{dinheiro(valor)}** na ELITE RP, enviada por {interaction.user.mention}.")
        except discord.Forbidden:
            pass


class PainelBancoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Consultar saldo", emoji="💳", style=discord.ButtonStyle.primary, custom_id="elite:banco:saldo")
    async def consultar(self, interaction: discord.Interaction, button: discord.ui.Button):
        membro = conta(interaction.user.id)
        await interaction.response.send_message(
            f"🏦 **BANCO CITY ELITE**\nTitular: {interaction.user.mention}\nSaldo disponível: **{dinheiro(int(membro.get('saldo', 0)))}**",
            ephemeral=True
        )

    @discord.ui.button(label="Enviar dinheiro", emoji="💸", style=discord.ButtonStyle.success, custom_id="elite:banco:transferir")
    async def transferir(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(TransferenciaModal())


class OLXAnuncioModal(discord.ui.Modal, title="Anunciar na OLX da cidade"):
    nome = discord.ui.TextInput(label="Nome do produto", placeholder="O que você está vendendo?", max_length=80)
    preco = discord.ui.TextInput(label="Preço em R$", placeholder="Ex.: 1500", max_length=12)
    descricao = discord.ui.TextInput(label="Descrição", style=discord.TextStyle.paragraph, max_length=700, required=False)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            preco = int(self.preco.value.strip())
        except ValueError:
            return await interaction.response.send_message("Digite um preço numérico válido.", ephemeral=True)
        if preco <= 0:
            return await interaction.response.send_message("O preço precisa ser maior que zero.", ephemeral=True)
        anuncio_id = str(economia["proximo_olx"])
        economia["proximo_olx"] += 1
        anuncio = {
            "nome": self.nome.value.strip(), "preco": preco,
            "descricao": self.descricao.value.strip() or "Sem descrição.",
            "vendedor": interaction.user.id, "status": "pendente",
            "criado_em": int(time.time())
        }
        economia["olx_anuncios"][anuncio_id] = anuncio
        salvar_economia()
        embed = embed_base("🛍️ NOVO ANÚNCIO — OLX CITY ELITE",
            f"**Vendedor:** {interaction.user.mention}\n**Produto:** {anuncio['nome']}\n"
            f"**Preço:** {dinheiro(preco)}\n**Descrição:** {anuncio['descricao']}\n\n"
            "Aguardando aprovação da administração.")
        await interaction.channel.send(embed=embed, view=AprovarOLXView(anuncio_id))
        await interaction.response.send_message("✅ Seu anúncio foi enviado para aprovação. Quando aprovado, aparecerá na OLX.", ephemeral=True)


class AprovarOLXView(discord.ui.View):
    def __init__(self, anuncio_id):
        super().__init__(timeout=None)
        self.anuncio_id = anuncio_id

    @discord.ui.button(label="Aprovar", emoji="✅", style=discord.ButtonStyle.success)
    async def aprovar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Somente a administração pode aprovar anúncios.", ephemeral=True)
        anuncio = economia["olx_anuncios"].get(self.anuncio_id)
        if not anuncio or anuncio.get("status") != "pendente":
            return await interaction.response.send_message("Este anúncio não está mais pendente.", ephemeral=True)
        anuncio["status"] = "aprovado"
        salvar_economia()
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="✅ Anúncio aprovado e disponível no painel da OLX.", view=self)

    @discord.ui.button(label="Recusar", emoji="❌", style=discord.ButtonStyle.danger)
    async def recusar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        anuncio = economia["olx_anuncios"].get(self.anuncio_id)
        if anuncio:
            anuncio["status"] = "recusado"
            salvar_economia()
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="❌ Anúncio recusado.", view=self)


class OLXSelect(discord.ui.Select):
    def __init__(self, anuncios):
        opcoes = [discord.SelectOption(
            label=a["nome"][:100],
            description=f"{dinheiro(int(a['preco']))} • vendedor: {str(a['vendedor'])[-6:]}"[:100],
            value=aid
        ) for aid, a in anuncios[:25]]
        super().__init__(placeholder="Escolha um produto para ver/comprar...", min_values=1, max_values=1, options=opcoes)

    async def callback(self, interaction: discord.Interaction):
        anuncio = economia["olx_anuncios"].get(self.values[0])
        if not anuncio or anuncio.get("status") != "aprovado":
            return await interaction.response.send_message("Esse anúncio não está mais disponível.", ephemeral=True)
        if int(anuncio["vendedor"]) == interaction.user.id:
            return await interaction.response.send_message("Você não pode comprar seu próprio anúncio.", ephemeral=True)
        embed = embed_base(f"🛍️ {anuncio['nome']}",
            f"**Preço:** {dinheiro(int(anuncio['preco']))}\n**Vendedor:** <@{anuncio['vendedor']}>\n"
            f"**Descrição:** {anuncio.get('descricao', 'Sem descrição.')}\n\nDeseja confirmar a compra?")
        await interaction.response.send_message(embed=embed, view=ConfirmarOLXView(self.values[0]), ephemeral=True)


class OLXView(discord.ui.View):
    def __init__(self, anuncios):
        super().__init__(timeout=180)
        self.add_item(OLXSelect(anuncios))

    @discord.ui.button(label="Anunciar produto", emoji="📦", style=discord.ButtonStyle.success)
    async def anunciar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(OLXAnuncioModal())


class ConfirmarOLXView(discord.ui.View):
    def __init__(self, anuncio_id):
        super().__init__(timeout=120)
        self.anuncio_id = anuncio_id

    @discord.ui.button(label="Confirmar compra", emoji="✅", style=discord.ButtonStyle.success)
    async def comprar(self, interaction: discord.Interaction, button: discord.ui.Button):
        anuncio = economia["olx_anuncios"].get(self.anuncio_id)
        if not anuncio or anuncio.get("status") != "aprovado":
            return await interaction.response.edit_message(content="Anúncio indisponível.", embed=None, view=None)
        comprador = conta(interaction.user.id)
        preco = int(anuncio["preco"])
        if int(comprador.get("saldo", 0)) < preco:
            return await interaction.response.send_message(f"Saldo insuficiente. Seu saldo: {dinheiro(int(comprador.get('saldo', 0)))}.", ephemeral=True)
        vendedor_id = int(anuncio["vendedor"])
        if vendedor_id == interaction.user.id:
            return await interaction.response.send_message("Você não pode comprar seu próprio produto.", ephemeral=True)
        vendedor = conta(vendedor_id)
        comprador["saldo"] -= preco
        vendedor["saldo"] += preco
        comprador.setdefault("inventario", {})
        nome = anuncio["nome"]
        comprador["inventario"][nome] = int(comprador["inventario"].get(nome, 0)) + 1
        anuncio["status"] = "vendido"
        anuncio["comprador"] = interaction.user.id
        salvar_economia()
        await interaction.response.edit_message(
            content=f"✅ Compra concluída! **{nome}** foi registrado no seu inventário.\n"
                    f"**{dinheiro(preco)}** foi transferido ao vendedor.", embed=None, view=None
        )
        guild = interaction.guild
        if guild:
            try:
                membro_vendedor = guild.get_member(vendedor_id) or await guild.fetch_member(vendedor_id)
                await membro_vendedor.send(f"💰 Seu anúncio **{nome}** foi vendido por {dinheiro(preco)}. O pagamento foi creditado na sua conta da ELITE RP.")
            except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                pass

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Compra cancelada.", embed=None, view=None)


class PainelOLXView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ver produtos", emoji="🔎", style=discord.ButtonStyle.primary, custom_id="elite:olx:ver")
    async def ver(self, interaction: discord.Interaction, button: discord.ui.Button):
        anuncios = [(k, v) for k, v in economia["olx_anuncios"].items() if v.get("status") == "aprovado"]
        if not anuncios:
            return await interaction.response.send_message("Ainda não há produtos aprovados na OLX.", ephemeral=True)
        embed = embed_base("🛍️ OLX — COMÉRCIO DOS MEMBROS", "Escolha um produto. O pagamento vai direto ao vendedor e a compra entra no seu inventário.")
        await interaction.response.send_message(embed=embed, view=OLXView(anuncios), ephemeral=True)

    @discord.ui.button(label="Anunciar produto", emoji="📦", style=discord.ButtonStyle.success, custom_id="elite:olx:anunciar")
    async def anunciar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(OLXAnuncioModal())


class PainelBancoViewPublico(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Consultar saldo", emoji="💳", style=discord.ButtonStyle.primary, custom_id="elite:banco:saldo:publico")
    async def saldo(self, interaction: discord.Interaction, button: discord.ui.Button):
        membro = conta(interaction.user.id)
        await interaction.response.send_message(f"🏦 Seu saldo na ELITE RP é **{dinheiro(int(membro.get('saldo', 0)))}**.", ephemeral=True)

    @discord.ui.button(label="Transferir dinheiro", emoji="💸", style=discord.ButtonStyle.success, custom_id="elite:banco:transferir:publico")
    async def transferir(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(TransferenciaModal())


# ------------------------- PAINEL ADMIN -------------------------

class GerenciarEmpregoModal(discord.ui.Modal, title="Gerenciar salário e vagas"):
    emprego = discord.ui.TextInput(label="Nome exato do emprego", placeholder="Ex.: Detetive", max_length=80)
    salario = discord.ui.TextInput(label="Novo salário por 24h (R$)", placeholder="10000", max_length=10)
    vagas = discord.ui.TextInput(label="Limite total de vagas", placeholder="6", max_length=4)

    async def on_submit(self, interaction: discord.Interaction):
        if not eh_admin(interaction):
            return await interaction.response.send_message("Sem permissão.", ephemeral=True)
        nome = str(self.emprego.value).strip()
        if nome not in SALARIOS_EMPREGOS:
            return await interaction.response.send_message(
                "Emprego não encontrado. Use o nome exato mostrado em /empregos.", ephemeral=True
            )
        try:
            salario = int(str(self.salario.value).strip())
            vagas = int(str(self.vagas.value).strip())
            if salario < 0 or vagas < 1:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message(
                "Informe salário igual ou maior que zero e pelo menos uma vaga.", ephemeral=True
            )
        SALARIOS_EMPREGOS[nome] = salario
        LIMITE_VAGAS_EMPREGOS[nome] = vagas
        economia.setdefault("config_empregos", {})[nome] = {"salario": salario, "vagas": vagas}
        salvar_economia()
        await interaction.response.send_message(
            f"✅ **{nome}** atualizado! Salário: **{dinheiro(salario)} / 24h** • Vagas: **{vagas}**.",
            ephemeral=True
        )


class PainelAdminView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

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
        await interaction.response.send_message(
            "📢 **Escolha quem será mencionado no aviso:**",
            view=EscolherMencaoAvisoView(), ephemeral=True
        )

    @discord.ui.button(label="Ver empregos e salários", emoji="💼",
                       style=discord.ButtonStyle.secondary, row=3)
    async def ver_empregos(self, interaction, button):
        linhas = [f"• **{nome}** — {dinheiro(valor)} / 24h" for nome, valor in SALARIOS_EMPREGOS.items()]
        await interaction.response.send_message(embed=embed_base("💼 Empregos e salários", "\n".join(linhas)), ephemeral=True)

    @discord.ui.button(label="Editar salário/vagas", emoji="🧾",
                       style=discord.ButtonStyle.primary, row=3)
    async def editar_emprego(self, interaction, button):
        await interaction.response.send_modal(GerenciarEmpregoModal())

    @discord.ui.button(label="Ver vagas", emoji="📋",
                       style=discord.ButtonStyle.secondary, row=3)
    async def ver_vagas(self, interaction, button):
        linhas = [
            f"• **{nome}** — {vagas_ocupadas(nome)}/{LIMITE_VAGAS_EMPREGOS.get(nome, 8)} ocupadas; {vagas_disponiveis(nome)} livres"
            for nome in EMPREGOS
        ]
        await interaction.response.send_message(
            embed=embed_base("📋 VAGAS DE EMPREGO", "\n".join(linhas)), ephemeral=True
        )

    @discord.ui.button(label="Resetar economia", emoji="🔄",
                       style=discord.ButtonStyle.danger, row=2)
    async def resetar(self, interaction, button):
        await interaction.response.send_message(
            "⚠️ Confirma o reset da economia? IDs e apelidos não serão alterados.",
            view=ConfirmarResetView(), ephemeral=True
        )


    @discord.ui.button(label="Gerenciar carros", emoji="🚘", style=discord.ButtonStyle.primary, row=4)
    async def gerenciar_carros(self, interaction, button):
        await interaction.response.send_message(
            "🚘 **CONCESSIONÁRIA**\nUse `/cadastrar-carro` para adicionar um veículo e `/remover-carro` para retirar um do catálogo.\nUse `/publicar-loja-carros` no canal de carros para fixar a mensagem da loja.", ephemeral=True)

    @discord.ui.button(label="Gerenciar casas", emoji="🏡", style=discord.ButtonStyle.primary, row=4)
    async def gerenciar_casas(self, interaction, button):
        await interaction.response.send_message(
            "🏡 **IMOBILIÁRIA**\nUse `/cadastrar-casa` para adicionar um imóvel e `/remover-casa` para retirar um do catálogo.\nUse `/publicar-imobiliaria` no canal de casas para fixar a mensagem da loja.", ephemeral=True)

    @discord.ui.button(label="Mercado dos membros", emoji="🤝", style=discord.ButtonStyle.secondary, row=4)
    async def mercado_membros(self, interaction, button):
        await interaction.response.send_message(
            "🤝 Os membros anunciam com `/anunciar-venda`. O anúncio chega para aprovação administrativa; depois de aprovado, aparece em `/mercado`.\n\n"
            "🛍️ Para o comércio geral dos moradores, publique o painel com `/publicar-olx`.\n"
            "🏦 Para o banco, publique com `/publicar-banco`.", ephemeral=True)

    @discord.ui.button(label="Publicar Banco e OLX", emoji="🏦", style=discord.ButtonStyle.success, row=4)
    async def publicar_banco_olx(self, interaction, button):
        await interaction.response.send_message(
            "🏦 **Banco:** use `/publicar-banco` no canal bancário.\n"
            "🛍️ **OLX:** use `/publicar-olx` no canal de comércio.\n\n"
            "Os dois comandos publicam painéis fixos com botões para os membros.", ephemeral=True)

    @discord.ui.button(label="Solicitações de emprego", emoji="📨", style=discord.ButtonStyle.secondary, row=4)
    async def solicitacoes_emprego(self, interaction, button):
        canal = interaction.guild.get_channel(CANAL_EMPREGO_ID)
        if canal is None:
            return await interaction.response.send_message(
                "Não encontrei o canal de solicitações de emprego. Confira CANAL_EMPREGO_ID.", ephemeral=True
            )
        await interaction.response.send_message(
            f"📨 As solicitações e os botões **Aprovar/Recusar** ficam em {canal.mention}.\n"
            f"Os cargos de staff autorizados são " + " e ".join(f"<@&{rid}>" for rid in sorted(CARGOS_STAFF_EMPREGO_IDS)) + ".\n"
            "Ao aprovar, o bot atribui o cargo da profissão e atualiza o emprego do membro.",
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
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
                    "ultimo_salario": 0,
                    "garagem": [],
                    "imoveis": []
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
    def __init__(self, usuario_id, emprego, emprego_anterior=None):
        super().__init__(timeout=7 * 24 * 60 * 60)
        self.usuario_id = usuario_id
        self.emprego = emprego
        self.emprego_anterior = emprego_anterior

    async def interaction_check(self, interaction):
        if not pode_aprovar_emprego(interaction):
            await interaction.response.send_message(
                "Somente a administração ou os cargos de staff autorizados podem avaliar solicitações.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Aprovar", emoji="✅", style=discord.ButtonStyle.success)
    async def aprovar(self, interaction, button):
        membro = conta(self.usuario_id)
        emprego_atual = membro.get("emprego")
        if emprego_atual == self.emprego:
            return await interaction.response.send_message(
                "Esse membro já trabalha nessa profissão.", ephemeral=True
            )
        if vagas_disponiveis(self.emprego) <= 0:
            return await interaction.response.send_message(
                f"❌ Não há vagas para **{self.emprego}**. Limite: {LIMITE_VAGAS_EMPREGOS.get(self.emprego, 8)}.",
                ephemeral=True
            )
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
        membro["emprego"] = self.emprego
        salvar_economia()
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"✅ Solicitação aprovada por {interaction.user.mention}.", view=self
        )
        aviso_cargo = ("Cargo correspondente entregue." if cargo_ok else
            "⚠️ Não consegui entregar o cargo. Confira Gerenciar Cargos e a hierarquia do bot.")
        anterior = f"\nEmprego anterior: **{emprego_atual}**." if emprego_atual else ""
        await interaction.followup.send(
            f"Emprego **{self.emprego}** atribuído a <@{self.usuario_id}>.{anterior}\n{aviso_cargo}"
        )

    @discord.ui.button(label="Recusar", emoji="❌", style=discord.ButtonStyle.danger)
    async def recusar(self, interaction, button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"❌ Solicitação recusada por {interaction.user.mention}.", view=self
        )


class ConfirmarSolicitacaoEmpregoView(discord.ui.View):
    def __init__(self, usuario_id, emprego, emprego_anterior):
        super().__init__(timeout=120)
        self.usuario_id = usuario_id
        self.emprego = emprego
        self.emprego_anterior = emprego_anterior

    @discord.ui.button(label="Confirmar solicitação", emoji="📨", style=discord.ButtonStyle.success)
    async def confirmar(self, interaction, button):
        if interaction.user.id != self.usuario_id:
            return await interaction.response.send_message("Essa solicitação não é sua.", ephemeral=True)
        canal = interaction.guild.get_channel(CANAL_EMPREGO_ID)
        if canal is None:
            return await interaction.response.send_message("Canal de empregos não encontrado.", ephemeral=True)
        if vagas_disponiveis(self.emprego) <= 0:
            return await interaction.response.send_message("Essa profissão está sem vagas no momento.", ephemeral=True)
        embed = embed_base(
            "🔄 SOLICITAÇÃO DE TROCA DE EMPREGO",
            f"**Membro:** {interaction.user.mention}\n"
            f"**Emprego atual:** {self.emprego_anterior}\n"
            f"**Emprego desejado:** {self.emprego}\n"
            f"**Salário novo:** {dinheiro(SALARIOS_EMPREGOS[self.emprego])} / 24h\n"
            f"**Vagas restantes:** {vagas_disponiveis(self.emprego)}\n"
            "Ao aprovar, o emprego e o cargo anteriores serão substituídos."
        )
        mencoes_staff = " ".join(f"<@&{rid}>" for rid in CARGOS_STAFF_EMPREGO_IDS)
        await canal.send(
            content=f"📨 Solicitação aguardando avaliação: {mencoes_staff}",
            embed=embed,
            view=AprovarEmpregoView(self.usuario_id, self.emprego, self.emprego_anterior),
            allowed_mentions=discord.AllowedMentions(roles=True, users=True)
        )
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"✅ Pedido de troca de **{self.emprego_anterior}** para **{self.emprego}** enviado. Você continua no emprego atual até a aprovação.",
            view=self
        )


class EmpregoSelect(discord.ui.Select):
    def __init__(self, categoria="publicos"):
        nomes = EMPREGOS_PUBLICOS if categoria == "publicos" else EMPREGOS_PRIVADOS
        opcoes = [
            discord.SelectOption(
                label=emprego,
                value=emprego,
                description=f"Salário: {dinheiro(SALARIOS_EMPREGOS[emprego])} a cada 24h"
            )
            for emprego in nomes
        ]
        super().__init__(
            placeholder=("🏛️ Escolha um cargo público..." if categoria == "publicos"
                         else "💼 Escolha uma profissão..."),
            min_values=1, max_values=1, options=opcoes,
            custom_id=f"elite:emprego:{categoria}"
        )

    async def callback(self, interaction):
        emprego = self.values[0]
        membro = conta(interaction.user.id)
        atual = membro.get("emprego")
        if atual == emprego:
            return await interaction.response.send_message("Você já trabalha nessa profissão.", ephemeral=True)
        restantes = vagas_disponiveis(emprego)
        if restantes <= 0:
            return await interaction.response.send_message(
                f"❌ **{emprego}** está sem vagas. Limite: {LIMITE_VAGAS_EMPREGOS.get(emprego, 8)}.", ephemeral=True
            )
        if atual:
            return await interaction.response.send_message(
                embed=embed_base(
                    "🔄 CONFIRMAR TROCA DE EMPREGO",
                    f"Você já trabalha como **{atual}**.\n"
                    f"Deseja solicitar a troca para **{emprego}**?\n\n"
                    "Seu emprego atual só será substituído se a administração aprovar."
                ),
                view=ConfirmarSolicitacaoEmpregoView(interaction.user.id, emprego, atual),
                ephemeral=True
            )
        canal = interaction.guild.get_channel(CANAL_EMPREGO_ID)
        if canal is None:
            return await interaction.response.send_message(
                "Não encontrei o canal de solicitações. Confira o ID configurado.", ephemeral=True
            )
        embed = embed_base(
            "📋 NOVA SOLICITAÇÃO DE EMPREGO",
            f"**Membro:** {interaction.user.mention}\n"
            f"**Emprego solicitado:** {emprego}\n"
            f"**Salário:** {dinheiro(SALARIOS_EMPREGOS[emprego])} / 24h\n"
            f"**Vagas restantes:** {restantes}\n"
            f"**ID Discord:** `{interaction.user.id}`"
        )
        mencoes_staff = " ".join(f"<@&{rid}>" for rid in CARGOS_STAFF_EMPREGO_IDS)
        await canal.send(
            content=f"📨 Solicitação aguardando avaliação: {mencoes_staff}",
            embed=embed,
            view=AprovarEmpregoView(interaction.user.id, emprego),
            allowed_mentions=discord.AllowedMentions(roles=True, users=True)
        )
        await interaction.response.send_message(
            f"✅ Sua solicitação para **{emprego}** foi enviada. Aguarde a aprovação.", ephemeral=True
        )


class EmpregoView(discord.ui.View):
    def __init__(self, timeout=180):
        super().__init__(timeout=timeout)
        self.add_item(EmpregoSelect("publicos"))
        self.add_item(EmpregoSelect("privados"))


# ------------------------- EVENTOS -------------------------

_views_persistentes_registradas = False

@bot.event
async def on_ready():
    global _views_persistentes_registradas
    if not cobrar_imposto_diario.is_running():
        cobrar_imposto_diario.start()
    if not _views_persistentes_registradas:
        bot.add_view(PainelCarrosView())
        bot.add_view(PainelCasasView())
        bot.add_view(EmpregoView(timeout=None))
        bot.add_view(PainelBancoViewPublico())
        bot.add_view(PainelOLXView())
        _views_persistentes_registradas = True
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
    guia = embed_base(
        "👋 BEM-VINDO(A) À ELITE ROLEPLAY!",
        f"Olá, {member.mention}! Seu cadastro inicial foi criado.\n\n"
        f"🪪 **1. Seu ID:** `/pedir-id`\n"
        f"💼 **2. Escolha um trabalho:** `/empregos` e `/solicitar-emprego`\n"
        f"✅ **3. Aguarde:** a administração precisa aprovar seu emprego.\n"
        f"💵 **4. Receba:** use `/pedir-salario` uma vez a cada 24 horas.\n"
        f"💰 **5. Consulte seu dinheiro:** `/saldo`\n"
        f"🎒 **6. Veja seus itens:** `/inventario`\n"
        f"🛒 **7. Acesse as compras:** `/loja` e `/mercado`\n\n"
        f"Leia as regras da cidade e respeite os demais moradores. Bom RP!"
    )
    try:
        await member.send(embed=guia)
    except (discord.Forbidden, discord.HTTPException):
        print(f"Não foi possível enviar o guia de boas-vindas para {member.id}.")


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


@bot.tree.command(name="publicar-painel-empregos", description="Admin: publicar o painel fixo de empregos")
async def publicar_painel_empregos(interaction: discord.Interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode publicar o painel.", ephemeral=True)
    canal = interaction.guild.get_channel(CANAL_EMPREGO_ID)
    if canal is None:
        return await interaction.response.send_message("Canal de empregos não encontrado. Confira CANAL_EMPREGO_ID.", ephemeral=True)
    embed = embed_base(
        "💼 CENTRAL DE EMPREGOS — ELITE ROLEPLAY",
        "Escolha uma das listas abaixo para solicitar sua vaga.\n"
        "A solicitação será enviada à equipe para aprovação.\n\n"
        "🏛️ **Governo e serviços públicos** — PRF, polícia, saúde e outros.\n"
        "🏢 **Empresas e profissões** — comércio, transporte, serviços e RP clandestino fictício.\n\n"
        "💵 Consulte os pagamentos com `/empregos`. Salários disponíveis a cada 24 horas após contratação."
    )
    await canal.send(embed=embed, view=EmpregoView(timeout=None))
    await interaction.response.send_message(f"✅ Painel de empregos publicado em {canal.mention}.", ephemeral=True)


@bot.tree.command(name="empregos", description="Ver os empregos e salários da cidade")
async def empregos(interaction: discord.Interaction):
    publicos = "\n".join(f"• **{nome}** — {dinheiro(SALARIOS_EMPREGOS[nome])} / 24h — {vagas_disponiveis(nome)} vaga(s)" for nome in EMPREGOS_PUBLICOS)
    privados = "\n".join(f"• **{nome}** — {dinheiro(SALARIOS_EMPREGOS[nome])} / 24h — {vagas_disponiveis(nome)} vaga(s)" for nome in EMPREGOS_PRIVADOS)
    embed = embed_base(
        "💼 CENTRAL DE CARREIRAS — ELITE RP",
        "Escolha uma profissão em `/solicitar-emprego`. A contratação depende de aprovação.\n"
        "O salário pode ser solicitado uma vez a cada 24 horas com `/pedir-salario`."
    )
    embed.add_field(name="🏛️ Governo e serviços públicos", value=publicos, inline=False)
    embed.add_field(name="🏢 Empresas e serviços", value=privados, inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="publicar-banco", description="Admin: publicar o painel bancário para os membros")
async def publicar_banco(interaction: discord.Interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode publicar o painel.", ephemeral=True)
    embed = embed_base("🏦 BANCO CITY ELITE", "Consulte seu saldo e transfira dinheiro para outros moradores.\n\n💳 **Consultar saldo** — veja quanto você possui.\n💸 **Transferir dinheiro** — envie dinheiro usando o ID do Discord do destinatário.")
    await interaction.channel.send(embed=embed, view=PainelBancoViewPublico())
    await interaction.response.send_message("✅ Painel do banco publicado neste canal.", ephemeral=True)


@bot.tree.command(name="publicar-olx", description="Admin: publicar o comércio/OLX dos membros")
async def publicar_olx(interaction: discord.Interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode publicar o painel.", ephemeral=True)
    embed = embed_base("🛍️ OLX CITY ELITE — COMÉRCIO DOS MEMBROS", "Compre e venda produtos entre moradores.\n\n📦 **Anunciar produto** — envie nome, preço e descrição. O anúncio precisa ser aprovado pela administração.\n🔎 **Ver produtos** — consulte anúncios aprovados e compre com seu saldo.\n💰 O pagamento é transferido automaticamente ao vendedor após a confirmação.")
    await interaction.channel.send(embed=embed, view=PainelOLXView())
    await interaction.response.send_message("✅ Painel da OLX publicado neste canal.", ephemeral=True)


@bot.tree.command(name="banco", description="Abrir banco, consultar saldo ou transferir dinheiro")
async def banco(interaction: discord.Interaction):
    membro = conta(interaction.user.id)
    embed = embed_base("🏦 BANCO CITY ELITE", f"Titular: {interaction.user.mention}\nSaldo: **{dinheiro(int(membro.get('saldo', 0)))}**\n\nUse os botões para consultar ou transferir dinheiro.")
    await interaction.response.send_message(embed=embed, view=PainelBancoViewPublico(), ephemeral=True)


@bot.tree.command(name="olx", description="Abrir o comércio dos membros")
async def olx(interaction: discord.Interaction):
    anuncios = [(k, v) for k, v in economia["olx_anuncios"].items() if v.get("status") == "aprovado"]
    embed = embed_base("🛍️ OLX CITY ELITE", "Anuncie produtos ou confira o que os moradores estão vendendo.")
    if anuncios:
        for _, anuncio in anuncios[:10]:
            embed.add_field(name=anuncio["nome"], value=f"{dinheiro(int(anuncio['preco']))} • vendedor <@{anuncio['vendedor']}>", inline=False)
    else:
        embed.description = "Ainda não há produtos aprovados. Você pode enviar o primeiro anúncio pelo botão."
    await interaction.response.send_message(embed=embed, view=PainelOLXView(), ephemeral=True)


@bot.tree.command(name="painel-admin", description="Abrir painel administrativo")
async def painel_admin(interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message(
            "⛔ Você não tem permissão para abrir o painel.", ephemeral=True
        )
    embed = embed_base(
        "👑 PAINEL ADMINISTRATIVO — ELITE ROLEPLAY",
        "Gerencie a cidade por aqui. Tema dourado da ELITE RP.\n\n"
        "🎒 Adicionar item à mochila\n"
        "🛒 Cadastrar produto com foto da galeria usando /cadastrar-produto\n"
        "📦 Consultar estoque\n"
        "📊 Ver resumo da economia\n"
        "💼 Gerenciar empregos e cargos\n"
        "💰 Salários por profissão (pedido a cada 24h)\n"
        "🧾 Editar salário e limite de vagas por profissão\n"
        "📋 Consultar vagas ocupadas e disponíveis\n"
        "🛡️ Advertir, aplicar timeout, expulsar ou banir membros\n"
        "📢 Enviar anúncios para o canal de avisos\n"
        "🔄 Resetar economia sem alterar IDs\n"
        "🚘 Gerenciar concessionária e veículos\n"
        "🏡 Gerenciar imobiliária e casas\n"
        "🤝 Aprovar vendas entre membros"
    )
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
    conta_membro = conta(membro.id)
    emprego_atual = conta_membro.get("emprego")
    if emprego_atual != emprego and vagas_disponiveis(emprego) <= 0:
        return await interaction.response.send_message(
            f"Não há vagas disponíveis para {emprego}.", ephemeral=True
        )
    conta_membro["emprego"] = emprego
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



# ------------------------- COMANDOS DAS LOJAS -------------------------

@bot.tree.command(name="cadastrar-carro", description="Admin: adicionar veículo à concessionária")
@discord.app_commands.describe(nome="Modelo do carro", preco="Preço em dinheiro do RP", estoque="Quantidade disponível", foto="Foto do veículo (opcional)")
async def cadastrar_carro(interaction: discord.Interaction, nome: str, preco: int, estoque: int, foto: Optional[discord.Attachment] = None):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode cadastrar veículos.", ephemeral=True)
    if not nome.strip() or preco < 1 or estoque < 1:
        return await interaction.response.send_message("Nome, preço e estoque precisam ser válidos.", ephemeral=True)
    if foto and not (foto.content_type or "").startswith("image/"):
        return await interaction.response.send_message("Anexe uma imagem válida.", ephemeral=True)
    item_id = str(max([int(x) for x in economia["veiculos"] if str(x).isdigit()] or [0]) + 1)
    economia["veiculos"][item_id] = {"nome": nome.strip(), "preco": preco, "estoque": estoque, "imagem": foto.url if foto else ""}
    salvar_economia()
    await interaction.response.send_message(f"✅ **{nome}** cadastrado na concessionária por {dinheiro(preco)}. Estoque: {estoque}.", ephemeral=True)


@bot.tree.command(name="cadastrar-casa", description="Admin: adicionar imóvel à imobiliária")
@discord.app_commands.describe(nome="Nome ou tipo do imóvel", preco="Preço em dinheiro do RP", estoque="Quantidade disponível", foto="Foto do imóvel (opcional)")
async def cadastrar_casa(interaction: discord.Interaction, nome: str, preco: int, estoque: int = 1, foto: Optional[discord.Attachment] = None):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode cadastrar imóveis.", ephemeral=True)
    if not nome.strip() or preco < 1 or estoque < 1:
        return await interaction.response.send_message("Nome, preço e estoque precisam ser válidos.", ephemeral=True)
    if foto and not (foto.content_type or "").startswith("image/"):
        return await interaction.response.send_message("Anexe uma imagem válida.", ephemeral=True)
    item_id = str(max([int(x) for x in economia["casas"] if str(x).isdigit()] or [0]) + 1)
    economia["casas"][item_id] = {"nome": nome.strip(), "preco": preco, "estoque": estoque, "imagem": foto.url if foto else ""}
    salvar_economia()
    await interaction.response.send_message(f"✅ **{nome}** cadastrado na imobiliária por {dinheiro(preco)}. Estoque: {estoque}.", ephemeral=True)


@bot.tree.command(name="remover-carro", description="Admin: remover veículo do catálogo")
async def remover_carro(interaction: discord.Interaction, nome: str):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    item_id = next((k for k, v in economia["veiculos"].items() if v["nome"].casefold() == nome.casefold()), None)
    if not item_id:
        return await interaction.response.send_message("Veículo não encontrado.", ephemeral=True)
    item = economia["veiculos"].pop(item_id)
    salvar_economia()
    await interaction.response.send_message(f"🗑️ **{item['nome']}** removido da concessionária.", ephemeral=True)


@bot.tree.command(name="remover-casa", description="Admin: remover imóvel do catálogo")
async def remover_casa(interaction: discord.Interaction, nome: str):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    item_id = next((k for k, v in economia["casas"].items() if v["nome"].casefold() == nome.casefold()), None)
    if not item_id:
        return await interaction.response.send_message("Imóvel não encontrado.", ephemeral=True)
    item = economia["casas"].pop(item_id)
    salvar_economia()
    await interaction.response.send_message(f"🗑️ **{item['nome']}** removido da imobiliária.", ephemeral=True)


@bot.tree.command(name="publicar-loja-carros", description="Admin: publicar mensagem fixa da concessionária neste canal")
async def publicar_loja_carros(interaction: discord.Interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    embed = embed_base("🚘 CONCESSIONÁRIA CITY ELITE", "Bem-vindo à concessionária!\nClique no botão para ver os veículos, conferir os preços e confirmar sua compra. O valor será descontado do seu saldo.")
    await interaction.channel.send(embed=embed, view=PainelCarrosView())
    await interaction.response.send_message("✅ Mensagem da concessionária publicada neste canal.", ephemeral=True)


@bot.tree.command(name="publicar-imobiliaria", description="Admin: publicar mensagem fixa da imobiliária neste canal")
async def publicar_imobiliaria(interaction: discord.Interaction):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Sem permissão.", ephemeral=True)
    embed = embed_base("🏡 IMOBILIÁRIA CITY ELITE", "Encontre sua casa na cidade!\nClique no botão para ver os imóveis, conferir os preços e confirmar sua compra. O valor será descontado do seu saldo.")
    await interaction.channel.send(embed=embed, view=PainelCasasView())
    await interaction.response.send_message("✅ Mensagem da imobiliária publicada neste canal.", ephemeral=True)


@bot.tree.command(name="meus-bens", description="Consultar seus carros e imóveis registrados")
async def meus_bens(interaction: discord.Interaction):
    membro = conta(interaction.user.id)
    carros = "\n".join(f"• {x['nome']}" for x in membro["garagem"]) or "Nenhum veículo registrado."
    casas = "\n".join(f"• {x['nome']}" for x in membro["imoveis"]) or "Nenhum imóvel registrado."
    embed = embed_base("🗂️ MEUS BENS — CITY ELITE")
    embed.add_field(name="🚘 Minha garagem", value=carros, inline=False)
    embed.add_field(name="🏡 Meus imóveis", value=casas, inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="anunciar-venda", description="Anunciar um carro ou casa que você possui para vender")
@discord.app_commands.describe(tipo="Escolha carro ou casa", nome="Nome exatamente como aparece em /meus-bens", preco="Preço pedido", foto="Foto do item (opcional)")
async def anunciar_venda(interaction: discord.Interaction, tipo: str, nome: str, preco: int, foto: Optional[discord.Attachment] = None):
    tipo = tipo.casefold().strip()
    if tipo not in ("carro", "casa") or preco < 1:
        return await interaction.response.send_message("Tipo deve ser `carro` ou `casa`, e o preço precisa ser maior que zero.", ephemeral=True)
    if foto and not (foto.content_type or "").startswith("image/"):
        return await interaction.response.send_message("Anexe uma imagem válida.", ephemeral=True)
    membro = conta(interaction.user.id)
    campo = "garagem" if tipo == "carro" else "imoveis"
    item = next((x for x in membro[campo] if x["nome"].casefold() == nome.casefold()), None)
    if not item:
        return await interaction.response.send_message("Você não possui esse item no seu cadastro. Confira `/meus-bens`.", ephemeral=True)
    anuncio_id = str(economia["proximo_anuncio"])
    economia["proximo_anuncio"] += 1
    economia["anuncios"][anuncio_id] = {"tipo": tipo, "nome": item["nome"], "preco": preco, "vendedor": interaction.user.id, "status": "pendente", "imagem": foto.url if foto else ""}
    salvar_economia()
    embed = embed_base("🤝 NOVO ANÚNCIO PARA APROVAÇÃO", f"**Vendedor:** {interaction.user.mention}\n**Item:** {item['nome']}\n**Tipo:** {tipo}\n**Preço:** {dinheiro(preco)}\n\nA administração deve aprovar antes de aparecer no mercado.")
    if foto:
        embed.set_image(url=foto.url)
    await interaction.channel.send(embed=embed, view=AprovarAnuncioView(anuncio_id))
    await interaction.response.send_message("✅ Seu anúncio foi enviado para aprovação. O item continua no seu cadastro até a venda ser concluída.", ephemeral=True)


@bot.tree.command(name="mercado", description="Ver carros e casas anunciados pelos membros")
async def mercado(interaction: discord.Interaction):
    anuncios = [(k, v) for k, v in economia["anuncios"].items() if v.get("status") == "aprovado"]
    if not anuncios:
        return await interaction.response.send_message("Ainda não há anúncios aprovados no mercado.", ephemeral=True)
    embed = embed_base("🤝 MERCADO DOS MEMBROS", "Escolha um anúncio. O pagamento vai ao vendedor e a propriedade será transferida após a confirmação.")
    for _, a in anuncios[:10]:
        embed.add_field(name=a["nome"], value=f"{a['tipo'].title()} • {dinheiro(int(a['preco']))} • Vendedor: <@{a['vendedor']}>", inline=False)
    await interaction.response.send_message(embed=embed, view=MercadoView(anuncios), ephemeral=True)




@bot.tree.command(name="imposto", description="Admin: definir o imposto diário da cidade")
@discord.app_commands.describe(valor="Valor em reais cobrado diariamente de cada membro; 0 desativa")
async def imposto(interaction: discord.Interaction, valor: int):
    if not eh_admin(interaction):
        return await interaction.response.send_message("Somente a administração pode configurar o imposto.", ephemeral=True)
    if valor < 0 or valor > 1_000_000_000:
        return await interaction.response.send_message("Informe um valor entre 0 e 1.000.000.000.", ephemeral=True)
    economia.setdefault("imposto", {"valor": 0, "ultima_cobranca": ""})
    economia["imposto"]["valor"] = valor
    salvar_economia()
    if valor == 0:
        mensagem = "🧾 Imposto diário desativado. Nenhuma cobrança será feita."
    else:
        mensagem = f"🧾 Imposto diário configurado em **{dinheiro(valor)} por membro**. A cobrança automática será feita uma vez por dia."
    await interaction.response.send_message(mensagem, ephemeral=True)


@tasks.loop(minutes=1)
async def cobrar_imposto_diario():
    if not bot.is_ready():
        return
    config = economia.setdefault("imposto", {"valor": 0, "ultima_cobranca": ""})
    valor = int(config.get("valor", 0) or 0)
    if valor <= 0:
        return
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    if config.get("ultima_cobranca") == hoje:
        return

    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return

    cobrados = 0
    sem_saldo = 0
    total = 0
    for membro_id, dados in economia.get("membros", {}).items():
        try:
            uid = int(membro_id)
            saldo = int(dados.get("saldo", 0))
        except (ValueError, TypeError, AttributeError):
            continue
        if guild.get_member(uid) is None:
            continue
        if saldo < valor:
            sem_saldo += 1
            continue
        dados["saldo"] = saldo - valor
        cobrados += 1
        total += valor

    # Grava a data mesmo se alguns membros não tiverem saldo, evitando cobranças repetidas.
    config["ultima_cobranca"] = hoje
    salvar_economia()
    canal = guild.get_channel(CANAL_AVISOS_ID)
    if canal:
        await canal.send(
            "🧾 **COBRANÇA DIÁRIA DE IMPOSTO — ELITE RP**\n"
            f"Valor por membro: **{dinheiro(valor)}**\n"
            f"Contas cobradas: **{cobrados}**\n"
            f"Membros sem saldo suficiente: **{sem_saldo}**\n"
            f"Total arrecadado: **{dinheiro(total)}**"
        )


@cobrar_imposto_diario.before_loop
async def antes_de_cobrar_imposto():
    await bot.wait_until_ready()


@bot.tree.command(name="top-money", description="Ver o ranking dos membros mais ricos da ELITE RP")
async def top_money(interaction: discord.Interaction):
    # O ranking usa os saldos salvos na economia do servidor.
    ranking = []
    for usuario_id, dados in economia.get("membros", {}).items():
        try:
            saldo = int(dados.get("saldo", 0))
            uid = int(usuario_id)
        except (TypeError, ValueError, AttributeError):
            continue
        ranking.append((uid, saldo))

    ranking.sort(key=lambda item: item[1], reverse=True)
    ranking = ranking[:10]

    embed = embed_base(
        "🏆 TOP MONEY — ELITE ROLEPLAY",
        "Os 10 membros com maior saldo na cidade."
    )
    if not ranking:
        embed.description = "Ainda não existem contas registradas no ranking."

    medalhas = ["🥇", "🥈", "🥉"]
    linhas = []
    for posicao, (uid, saldo) in enumerate(ranking, start=1):
        membro_servidor = interaction.guild.get_member(uid) if interaction.guild else None
        nome = membro_servidor.mention if membro_servidor else f"<@{uid}>"
        medalha = medalhas[posicao - 1] if posicao <= 3 else f"`#{posicao}`"
        linhas.append(f"{medalha} **{nome}** — **{dinheiro(saldo)}**")

    if linhas:
        embed.add_field(name="Ranking", value="\\n".join(linhas), inline=False)

    embed.set_footer(text="ELITE ROLEPLAY • Ranking atualizado ao executar o comando")
    await interaction.response.send_message(embed=embed)


# ------------------------- INICIALIZAÇÃO -------------------------

carregar_tudo()

if not TOKEN:
    raise RuntimeError("Configure a variável DISCORD_TOKEN no FadeHost.")

bot.run(TOKEN)
