
import discord
from discord import app_commands
import json
import os
import asyncio

TOKEN = os.getenv("DISCORD_TOKEN")

# PREENCHA COM OS IDS DO SEU DISCORD
GUILD_ID = 123456789012345678
ROLE_ID = 123456789012345678

ARQUIVO = "ids.json"
lock = asyncio.Lock()

intents = discord.Intents.default()
intents.members = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


def carregar():
    if os.path.exists(ARQUIVO):
        with open(ARQUIVO, "r") as f:
            return json.load(f)

    return {"next_id": 1, "members": {}}


def salvar(data):
    with open(ARQUIVO, "w") as f:
        json.dump(data, f, indent=4)


async def registrar(member):
    async with lock:
        data = carregar()
        uid = str(member.id)

        if uid in data["members"]:
            numero = data["members"][uid]
        else:
            numero = data["next_id"]
            data["members"][uid] = numero
            data["next_id"] += 1
            salvar(data)

    nome = member.display_name
    apelido = f"{numero:03d} | {nome}"
    apelido = apelido[:32]

    try:
        await member.edit(nick=apelido)
    except discord.Forbidden:
        print(f"Sem permissão para mudar apelido de {member}")

    cargo = member.guild.get_role(ROLE_ID)

    if cargo and cargo not in member.roles:
        try:
            await member.add_roles(cargo)
        except discord.Forbidden:
            print("Sem permissão para adicionar cargo")

    return numero


@client.event
async def on_ready():
    await tree.sync()
    print(f"ELITE ID online: {client.user}")


@client.event
async def on_member_join(member):
    if member.guild.id == GUILD_ID:
        numero = await registrar(member)
        print(f"ID {numero:03d} atribuído a {member}")


@tree.command(
    name="pedir-id",
    description="Registra seu ID na ELITE ROLEPLAY"
)
async def pedir_id(interaction: discord.Interaction):
    if interaction.guild_id != GUILD_ID:
        await interaction.response.send_message(
            "Este comando só funciona na ELITE ROLEPLAY.",
            ephemeral=True
        )
        return

    numero = await registrar(interaction.user)

    await interaction.response.send_message(
        f"✅ Seu ID **#{numero:03d}** foi registrado!\n"
        f"Seu novo apelido: **{numero:03d} | "
        f"{interaction.user.display_name}**\n"
        f"Cargo Com ID atribuído!",
        ephemeral=False
    )


if not TOKEN:
    raise RuntimeError("Configure DISCORD_TOKEN na hospedagem.")

client.run(TOKEN)
