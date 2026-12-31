
import discord
from discord.ext import commands
import json
import os

TOKEN = os.getenv("DISCORD_TOKEN")

GUILD_ID = 1559299342106365974
ROLE_ID = 1579012219348328448
DATA_FILE = "ids.json"

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

def carregar_ids():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    return {
        "ultimo_id": 0,
        "membros": {}
    }

def salvar_ids():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=4, ensure_ascii=False)

dados = carregar_ids()

def gerar_id(usuario_id):
    chave = str(usuario_id)

    if chave not in dados["membros"]:
        dados["ultimo_id"] += 1
        dados["membros"][chave] = dados["ultimo_id"]
        salvar_ids()

    return dados["membros"][chave]

async def configurar_membro(member):
    numero = gerar_id(member.id)

    try:
        await member.edit(
            nick=f"{numero:03d} | {member.name}"
        )
    except discord.Forbidden:
        print("Sem permissão para alterar apelido.")
    except discord.HTTPException as e:
        print(f"Erro no apelido: {e}")

    cargo = member.guild.get_role(ROLE_ID)

    if cargo:
        try:
            await member.add_roles(cargo)
        except discord.Forbidden:
            print("Sem permissão para adicionar cargo.")
        except discord.HTTPException as e:
            print(f"Erro no cargo: {e}")

@bot.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)

    bot.tree.copy_global_to(guild=guild)

    try:
        await bot.tree.sync(guild=guild)
        print("Comandos sincronizados!")
    except Exception as e:
        print(f"Erro ao sincronizar comandos: {e}")

    print(f"ELITE ID online: {bot.user}")

@bot.event
async def on_member_join(member):
    if member.guild.id != GUILD_ID:
        return

    await configurar_membro(member)

@bot.tree.command(
    name="pedir-id",
    description="Receber seu ID da ELITE RP"
)
async def pedir_id(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    try:
        numero = gerar_id(interaction.user.id)

        await interaction.followup.send(
            f"Seu ID na ELITE RP é: **{numero:03d}**",
            ephemeral=True
        )

    except Exception as e:
        print(f"Erro no comando pedir-id: {e}")

        await interaction.followup.send(
            "Ocorreu um erro ao buscar seu ID. Tente novamente.",
            ephemeral=True
        )

if not TOKEN:
    raise RuntimeError("Configure DISCORD_TOKEN no FadeHost!")

bot.run(TOKEN)
