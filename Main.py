
import discord
from discord.ext import commands
from discord import app_commands
import json
import os

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = 1559299342106365974
ROLE_ID = 1579012219348328448
DATA_FILE = "ids.json"

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

def carregar_ids():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"ultimo_id": 0, "membros": {}}

def salvar_ids(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

dados = carregar_ids()

@bot.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    bot.tree.copy_global_to(guild=guild)
    await bot.tree.sync(guild=guild)
    print(f"ELITE ID online: {bot.user}")

@bot.event
async def on_member_join(member):
    if member.guild.id != GUILD_ID:
        return

    chave = str(member.id)

    if chave not in dados["membros"]:
        dados["ultimo_id"] += 1
        dados["membros"][chave] = dados["ultimo_id"]
        salvar_ids(dados)

    numero = dados["membros"][chave]
    novo_nome = f"{numero:03d} | {member.name}"

    try:
        await member.edit(nick=novo_nome)
    except discord.Forbidden:
        print("Sem permissão para alterar apelido.")

    cargo = member.guild.get_role(ROLE_ID)
    if cargo:
        try:
            await member.add_roles(cargo)
        except discord.Forbidden:
            print("Sem permissão para adicionar cargo.")

@bot.tree.command(name="pedir-id", description="Receber seu ID do Elite RP")
async def pedir_id(interaction: discord.Interaction):
    chave = str(interaction.user.id)

    if chave not in dados["membros"]:
        dados["ultimo_id"] += 1
        dados["membros"][chave] = dados["ultimo_id"]
        salvar_ids(dados)

    numero = dados["membros"][chave]

    await interaction.response.send_message(
        f"Seu ID na ELITE RP é: **{numero:03d}**",
        ephemeral=True
    )

bot.run(TOKEN)
