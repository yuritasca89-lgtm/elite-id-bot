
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

bot = commands.Bot(command_prefix="!", intents=intents)

def carregar_ids():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if "membros" not in data:
                data["membros"] = {}

            if "ultimo_id" not in data:
                data["ultimo_id"] = max(
                    data["membros"].values(), default=0
                )

            return data

        except (json.JSONDecodeError, AttributeError):
            pass

    return {"ultimo_id": 0, "membros": {}}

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

@bot.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    bot.tree.copy_global_to(guild=guild)
    await bot.tree.sync(guild=guild)
    print(f"ELITE ID online: {bot.user}")
    print("Comando pedir-id sincronizado!")

@bot.event
async def on_member_join(member):
    if member.guild.id == GUILD_ID:
        numero = gerar_id(member.id)

        try:
            await member.edit(nick=f"{numero:03d} | {member.name}")
        except discord.HTTPException:
            pass

        cargo = member.guild.get_role(ROLE_ID)

        if cargo:
            try:
                await member.add_roles(cargo)
            except discord.HTTPException:
                pass

@bot.tree.command(name="pedir-id", description="Receber seu ID da ELITE RP")
async def pedir_id(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    numero = gerar_id(interaction.user.id)

    await interaction.followup.send(
        f"Seu ID na ELITE RP é: **{numero:03d}**",
        ephemeral=True
    )

bot.run(TOKEN)
