import discord
from discord import app_commands
from discord.ext import commands
import json, csv, os
from datetime import datetime, timedelta
##from zoneinfo import ZoneInfo

with open("config.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

TOKEN = CONFIG["bot_token"]
REQUEST_CHANNEL_ID = int(CONFIG["request_channel_id"])
LOG_CHANNEL_ID = int(CONFIG["log_channel_id"])
ADMIN_ROLE_ID = int(CONFIG["admin_role_id"])
COOLDOWN_MINUTES = CONFIG.get("cooldown_minutes", 1)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
cooldowns = {}

def load_code():
    with open("code.json", "r", encoding="utf-8") as f:
        return json.load(f)["code"]

def save_code(code):
    with open("code.json", "w", encoding="utf-8") as f:
        json.dump({"code": code}, f, indent=2)

def is_admin(interaction):
    return any(role.id == ADMIN_ROLE_ID for role in interaction.user.roles)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")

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
    with open("requests.csv", "a", newline="", encoding="utf-8") as f:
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
@app_commands.describe(code="The new code")
async def setcode(interaction: discord.Interaction, code: str):
    if not is_admin(interaction):
        await interaction.response.send_message("You are not allowed to use this command.", ephemeral=True)
        return

    save_code(code)
    await interaction.response.send_message("✅ Code updated.", ephemeral=True)

@bot.tree.command(name="export", description="Export request log CSV")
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
