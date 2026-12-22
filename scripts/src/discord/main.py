#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# dependencies = ["discord.py"]
# ///
import discord
from discord import app_commands
from discord.ext import commands
import csv, os, logging
from pathlib import Path
from datetime import datetime, timedelta
##from zoneinfo import ZoneInfo

TOKEN = (
    Path(os.environ.get("DISCORD_BOT_TOKEN_FILE", "/run/secrets/discord_bot_token"))
    .read_text()
    .strip()
)
REQUEST_CHANNEL_ID = int(os.environ["REQUEST_CHANNEL_ID"])
LOG_CHANNEL_ID = int(os.environ["LOG_CHANNEL_ID"])
GUILD = discord.Object(id=int(os.environ["GUILD_ID"]))
ADMIN_ROLE_ID = int(os.environ["ADMIN_ROLE_ID"])
COOLDOWN_MINUTES = float(os.environ.get("COOLDOWN_MINUTES", "1"))

CODE_FILE_PATH = Path("/state/code.txt")

logger = logging.getLogger("discord")
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
cooldowns = {}

def load_code() -> str:
    try:
        return CODE_FILE_PATH.read_text()
    except FileNotFoundError:
        return "Code not set. Ask an admin to run /setcode."

def save_code(code: str):
    CODE_FILE_PATH.write_text(code)

def is_admin(interaction):
    return any(role.id == ADMIN_ROLE_ID for role in interaction.user.roles)

@bot.event
async def setup_hook():
    # Commands are guild-only. The empty global sync removes globally registered
    # commands left over from earlier versions (they'd show up in DMs too).
    await bot.tree.sync(guild=GUILD)
    await bot.tree.sync()


@bot.event
async def on_ready():
    logger.info("Logged in as %s", bot.user)

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.channel.id != REQUEST_CHANNEL_ID:
        return

    if message.content.strip().lower() != "nutzung":
        return

    now = datetime.now()

    if message.author.id in cooldowns:
        if now < cooldowns[message.author.id]:
            await message.delete()
            return

    cooldowns[message.author.id] = now + timedelta(minutes=COOLDOWN_MINUTES)

    dm_sent = True
    try:
        await message.author.send(
            f"Hello {message.author.display_name},\n\nYour current code is:\n\n**{load_code()}**"
        )
    except Exception:
        dm_sent = False

    log_channel = bot.get_channel(LOG_CHANNEL_ID)
    if log_channel:
        embed = discord.Embed(title="📩 Code Request")
        embed.add_field(name="User", value=str(message.author), inline=False)
        embed.add_field(name="Display Name", value=message.author.display_name, inline=False)
        embed.add_field(name="User ID", value=str(message.author.id), inline=False)
        embed.add_field(name="Requested", value=now.strftime("%d.%m.%Y %H:%M:%S"), inline=False)
        embed.add_field(name="DM Status", value="✅ Sent" if dm_sent else "❌ Failed", inline=False)
        await log_channel.send(embed=embed)

    csv_exists = os.path.exists("requests.csv")
    with open("/state/requests.csv", "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not csv_exists:
            writer.writerow(["Date","Time","Username","Display Name","User ID","DM Sent"])
        writer.writerow([
            now.strftime("%d.%m.%Y"),
            now.strftime("%H:%M:%S"),
            str(message.author),
            message.author.display_name,
            message.author.id,
            "Yes" if dm_sent else "No"
        ])

    await message.delete()

@bot.tree.command(name="setcode", description="Update the code sent by the bot")
@app_commands.guilds(GUILD)
@app_commands.describe(code="The new code")
async def setcode(interaction: discord.Interaction, code: str):
    if not is_admin(interaction):
        await interaction.response.send_message("You are not allowed to use this command.", ephemeral=True)
        return

    save_code(code)
    await interaction.response.send_message("✅ Code updated.", ephemeral=True)

@bot.tree.command(name="export", description="Export request log CSV")
@app_commands.guilds(GUILD)
async def export(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message("You are not allowed to use this command.", ephemeral=True)
        return

    if not os.path.exists("requests.csv"):
        await interaction.response.send_message("No log file exists yet.", ephemeral=True)
        return

    await interaction.response.send_message(
        file=discord.File("requests.csv"),
        ephemeral=True
    )

bot.run(TOKEN)
