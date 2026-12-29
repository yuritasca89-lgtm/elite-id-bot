import discord
import json
import os

TOKEN = os.getenv("DISCORD_TOKEN")
DATA_FILE = "ids.json"

intents = discord.Intents.default()
intents.members = True

bot = discord.Client(intents=intents)

def carregar_ids():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {"next_id": 1, "members": {}}

data = carregar_ids()

def salvar_ids():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

@bot.event
async def on_ready():
    print(f"Bot conectado: {bot.user}")

@bot.event
async def on_member_join(member):
    user_id = str(member.id)

    if user_id not in data["members"]:
        numero = data["next_id"]
        data["members"][user_id] = numero
        data["next_id"] += 1
        salvar_ids()
    else:
        numero = data["members"][user_id]

    nome = member.name
    apelido = f"{numero:03d} | {nome}"

    try:
        await member.edit(nick=apelido)
        print(f"ID {numero} atribuído a {nome}")
    except discord.Forbidden:
        print("Sem permissão para alterar o apelido.")

bot.run(TOKEN)
