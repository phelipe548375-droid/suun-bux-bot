import os
import json
import asyncio
import discord
from discord.ext import commands
from io import BytesIO
from datetime import datetime
import qrcode

# ========= CONFIG =========
PREFIXO = "!"
CARGO_OWNER = "Owner"
CARGO_STAFF = "Staff"

ANUNCIOS_CANAL = "anuncios"
EVENTOS_CANAL = "eventos"
LOGS_CANAL = "logs-vendas"

TICKETS_CATEGORIA = "tickets"
COMPRAS_CATEGORIA = "compras"

CONFIG_ARQ = "config.json"

# ========= TOKEN =========
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN não definido")

# ========= BOT =========
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIXO, intents=intents)

# ========= AUXILIARES =========
def make_embed(titulo, desc="", footer=""):
    e = discord.Embed(title=titulo, description=desc)
    if footer:
        e.set_footer(text=footer)
    return e


def tem_perm(ctx):
    return (
        discord.utils.get(ctx.author.roles, name=CARGO_OWNER)
        or discord.utils.get(ctx.author.roles, name=CARGO_STAFF)
    )


def eh_owner(ctx):
    return discord.utils.get(ctx.author.roles, name=CARGO_OWNER)


def ler_config():
    try:
        with open(CONFIG_ARQ, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"pix_chave": "", "pix_nome": "", "pix_mensagem": ""}


def salvar_config(cfg):
    with open(CONFIG_ARQ, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


async def gerar_transcript_txt(channel, limit=200):
    linhas = []
    linhas.append(f"Canal: {channel.name}")
    linhas.append(f"Servidor: {channel.guild.name}")
    linhas.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    linhas.append("=" * 40)

    mensagens = [
        m async for m in channel.history(limit=limit, oldest_first=True)
    ]

    for m in mensagens:
        ts = m.created_at.strftime("%H:%M:%S")
        texto = m.content if m.content else "[sem texto]"
        linhas.append(f"[{ts}] {m.author}: {texto}")

    texto_final = "\n".join(linhas)
    nome = f"transcript-{channel.name}.txt"
    return nome, texto_final.encode("utf-8")

# ========= EVENTO =========
@bot.event
async def on_ready():
    print(f"✅ Bot online como {bot.user}")

# ========= COMANDOS =========
@bot.command()
async def ping(ctx):
    await ctx.reply("🏓 Pong")

@bot.command()
async def pix(ctx):
    cfg = ler_config()
    if not cfg["pix_chave"]:
        await ctx.reply("Pix não configurado.")
        return

    qr = qrcode.make(cfg["pix_chave"])
    buf = BytesIO()
    qr.save(buf, format="PNG")
    buf.seek(0)

    file = discord.File(buf, filename="pix.png")
    embed = make_embed(
        "💳 Pix",
        f"Chave: `{cfg['pix_chave']}`\n\nUse `!compra` após pagar."
    )
    embed.set_image(url="attachment://pix.png")
    await ctx.send(file=file, embed=embed)

@bot.command()
async def fechar(ctx):
    if not tem_perm(ctx):
        await ctx.reply("Sem permissão.")
        return

    nome = ctx.channel.name.lower()
    cat = ctx.channel.category.name.lower() if ctx.channel.category else ""

    if not (nome.startswith("ticket-") or nome.startswith("compra-") or cat in ["tickets", "compras"]):
        await ctx.reply("Não é ticket.")
        return

    log = discord.utils.get(ctx.guild.text_channels, name=LOGS_CANAL)
    if log:
        nome_arq, data = await gerar_transcript_txt(ctx.channel)
        await log.send(
            content=f"Ticket fechado por {ctx.author}",
            file=discord.File(BytesIO(data), filename=nome_arq)
        )

    await ctx.send("Fechando ticket...")
    await asyncio.sleep(3)
    await ctx.channel.delete()

# ========= START =========
bot.run(TOKEN)