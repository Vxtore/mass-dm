import discord
from discord.ext import commands
from discord import app_commands
import random
import asyncio
import time
from datetime import datetime
import logging
import json
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load configuration
def load_config():
    config_path = "config.json"
    if not os.path.exists(config_path):
        logger.error("config.json not found!")
        return None
    
    with open(config_path, 'r') as f:
        return json.load(f)

def load_dm_history():
    """Load DM history file"""
    history_path = "dm_history.json"
    if not os.path.exists(history_path):
        return {'dmed_users': []}
    
    with open(history_path, 'r') as f:
        return json.load(f)

def load_members():
    """Load member IDs file"""
    members_path = "members.json"
    if not os.path.exists(members_path):
        logger.error("members.json not found!")
        return {'member_ids': []}
    
    with open(members_path, 'r') as f:
        return json.load(f)

def save_dm_history(history):
    """Save DM history file"""
    with open('dm_history.json', 'w') as f:
        json.dump(history, f, indent=4)

config = load_config()
if not config:
    print("Error: Could not load config.json")
    exit(1)

dm_history = load_dm_history()

# Bot setup - using server members intent
intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)

# Global variables for tracking
dm_log = []
current_dm_session = None
dm_task = None

@bot.event
async def on_ready():
    global dm_task
    print(f'{bot.user} has connected to Discord!')
    print('------')
    print('Use the !startdm command to begin sending DMs')

async def get_filtered_members(guild, status_filter):
    """Get members from members.json - no intent required"""
    global dm_history
    members = []
    
    try:
        # Reload member IDs from members.json to use latest scraped IDs
        members_data = load_members()
        member_ids = members_data.get('member_ids', [])
        
        if not member_ids:
            logger.error("No member_ids in members.json")
            return []
        
        for raw_member_id in member_ids:
            try:
                member_id = int(raw_member_id)
            except (TypeError, ValueError):
                logger.warning(f"Invalid member ID in members.json: {raw_member_id}")
                continue
            
            try:
                member = await guild.fetch_member(member_id)
                
                # Small delay between member fetches to avoid rate limiting
                await asyncio.sleep(random.uniform(0.4, 1.0))
                
                # Skip bots
                if member.bot:
                    continue
                
                # Skip self
                if member.id == bot.user.id:
                    continue
                
                # Skip if already DMed
                if member.id in dm_history.get('dmed_users', []):
                    continue
                
                members.append(member)
            except discord.NotFound:
                logger.warning(f"Member {member_id} not found in guild")
            except Exception as e:
                logger.error(f"Error fetching member {member_id}: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error getting members: {str(e)}")
    
    return members

def create_embed():
    """Create the DM embed"""
    embed = discord.Embed(
        title="<a:Animated_Robux:1455930633942466724> 10,000 ROBUX GIVEAWAY <a:Animated_Robux:1455930633942466724>",
        description="""<a:Arrow_White:1455930636211716209> **Congrats!** You've been invited to join [**Dyno's Event Server**](https://discord.gg/etfb) <:Roblox_Verified:1455932248967741531>
**NOTE:** To claim your reward, you must complete the requirements below! <:Notes:1455930641203073024>

**1.** Join & stay in **Dyno's Event Server** <a:Icon_Star:1459612544800129068>
**2.** Invite **2–3 __NEW__ friends** to [**Dyno's Event Server**](https://discord.gg/etfb) <a:blob_tada:1455930647091613838>
**3.** Once joined, go to 🎁┃**huge-giveaway** and enter the giveaway!""",
        color=0x2ecc71
    )
    embed.set_image(url='https://media.discordapp.net/attachments/1434907822038057010/1450546539989565693/hq720.png?ex=696d1e3c&is=696bccbc&hm=856dd12645756fafb80ba148117129f285b472575d4830f6e4d80b6363f0cec2&=&format=webp&quality=lossless')
    embed.set_footer(text='Roblox Event')
    return embed

class DMButtonView(discord.ui.View):
    """View with DM action button"""
    def __init__(self):
        super().__init__()
        self.add_item(discord.ui.Button(
            label='🎉 | Claim',
            url='https://discord.gg/etfb',
            style=discord.ButtonStyle.link
        ))

async def auto_start_mass_dm():
    """Automatically start mass DM when bot is ready"""
    global current_dm_session, dm_log
    
    # Wait for bot to be ready
    await bot.wait_until_ready()
    await asyncio.sleep(30)  # Wait 30 seconds before starting member fetches
    
    guild_id = config.get('server_id')
    if not guild_id:
        logger.error("No server_id configured in config.json")
        return
    
    guild = bot.get_guild(guild_id)
    if not guild:
        logger.error(f"Guild with ID {guild_id} not found.")
        return
    
    logger.info(f"Starting mass DM to guild: {guild.name}")
    
    # Get filtered members
    members = await get_filtered_members(guild, "all")
    
    if not members:
        logger.info("No members found to DM (excluding already DMed users).")
        return
    
    logger.info(f"Sending DMs to {len(members)} members...")
    
    # Start DM session
    current_dm_session = {
        'started': datetime.now(),
        'total_members': len(members),
        'successful': 0,
        'failed': 0
    }
    dm_log = []
    
    # Shuffle members for randomization
    random.shuffle(members)
    
    # Create embed and button view
    embed = create_embed()
    button_view = DMButtonView()
    
    # Send DMs with random delay between each DM
    for index, member in enumerate(members):
        try:
            # Random delay before each DM (1-70 seconds)
            delay_seconds = random.randint(1, 70)
            logger.info(f"Waiting {delay_seconds}s before DMing {member} ({member.id})")
            await asyncio.sleep(delay_seconds)
            
            # Send DM
            try:
                await member.send(f"{member.mention}", embed=embed, view=button_view)
                current_dm_session['successful'] += 1
                
                # Add to history
                if member.id not in dm_history['dmed_users']:
                    dm_history['dmed_users'].append(member.id)
                    save_dm_history(dm_history)
                
                dm_log.append({
                    'user': str(member),
                    'user_id': member.id,
                    'status': 'Success',
                    'timestamp': datetime.now()
                })
                logger.info(f"DM sent to {member} ({member.id})")
            except discord.Forbidden:
                current_dm_session['failed'] += 1
                dm_log.append({
                    'user': str(member),
                    'user_id': member.id,
                    'status': 'Failed - DMs closed',
                    'timestamp': datetime.now()
                })
                logger.warning(f"Could not DM {member} - DMs closed")
            except Exception as e:
                current_dm_session['failed'] += 1
                dm_log.append({
                    'user': str(member),
                    'user_id': member.id,
                    'status': f'Failed - {str(e)}',
                    'timestamp': datetime.now()
                })
                logger.error(f"Error DMing {member}: {str(e)}")
            
            # Progress update every 10 members
            if (index + 1) % 10 == 0:
                logger.info(f"Progress: {index + 1}/{len(members)} DMs sent...")
        
        except asyncio.CancelledError:
            logger.info("DM session cancelled.")
            break
    
    # Final report
    duration = (datetime.now() - current_dm_session['started']).total_seconds()
    
    logger.info(f"Mass DM completed!")
    logger.info(f"Total: {current_dm_session['total_members']} | Successful: {current_dm_session['successful']} | Failed: {current_dm_session['failed']} | Duration: {duration:.2f}s")

@bot.command(name='dmlogs')
async def dm_logs(ctx):
    """View the logs from the last DM session"""
    global dm_log, current_dm_session
    
    if not dm_log:
        await ctx.send("No DM logs available.")
        return
    
    if not current_dm_session:
        await ctx.send("No active DM session.")
        return
    
    # Create log message
    log_text = "=== DM SESSION LOGS ===\n"
    
    for entry in dm_log:
        log_text += f"User: {entry['user']} (ID: {entry['user_id']}) | Status: {entry['status']}\n"
    
    # Split into multiple messages if too long
    if len(log_text) > 2000:
        chunks = [log_text[i:i+1900] for i in range(0, len(log_text), 1900)]
        for chunk in chunks:
            await ctx.send(f"```\n{chunk}\n```")
    else:
        await ctx.send(f"```\n{log_text}\n```")

@bot.command(name='dmstatus')
async def dm_status(ctx):
    """Check current DM session status"""
    global current_dm_session
    
    if not current_dm_session:
        await ctx.send("No active DM session.")
        return
    
    duration = (datetime.now() - current_dm_session['started']).total_seconds()
    
    status_embed = discord.Embed(
        title="Current DM Session Status",
        color=discord.Color.blue()
    )
    status_embed.add_field(name="Total Members", value=current_dm_session['total_members'], inline=True)
    status_embed.add_field(name="Successful", value=current_dm_session['successful'], inline=True)
    status_embed.add_field(name="Failed", value=current_dm_session['failed'], inline=True)
    status_embed.add_field(name="Duration", value=f"{duration:.2f} seconds", inline=False)
    status_embed.add_field(name="Progress", value=f"{((current_dm_session['successful'] + current_dm_session['failed']) / current_dm_session['total_members'] * 100):.1f}%", inline=False)
    
    await ctx.send(embed=status_embed)

@bot.command(name='startdm')
async def start_dm(ctx):
    """Manually start the mass DM session"""
    global dm_task
    
    if dm_task:
        await ctx.send("DM session already running!")
        return
    
    await ctx.send("Starting mass DM session...")
    dm_task = asyncio.create_task(auto_start_mass_dm())

# Anti-flag measures:
# 1. Random delays between messages (1-70 seconds spread)
# 2. Members shuffled randomly
# 3. Error handling for closed DMs
# 4. Respects Discord's rate limiting
# 5. Uses embeds instead of plain text
# 6. Includes filtering to avoid spamming unintended users
# 7. Proper logging for audit trail

# Run the bot
if __name__ == "__main__":
    bot_token = config.get('bot_token')
    if not bot_token or bot_token == "YOUR_BOT_TOKEN_HERE":
        print("Error: Please set bot_token in config.json")
        exit(1)
    bot.run(bot_token)
