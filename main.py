import os
import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import random
from datetime import datetime, timezone, timedelta
from database import Database
from keep_alive import keep_alive

# Start keep-alive server for Replit
keep_alive()

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)
db = Database()

# Check for Discord token
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
if not DISCORD_TOKEN:
    print("ERROR: DISCORD_TOKEN environment variable not set!")
    print("Please set your Discord bot token in the Secrets tab.")
    exit(1)

# Global error handler to prevent crashes
@bot.event
async def on_error(event, *args, **kwargs):
    print(f"Bot error in {event}: {args}")
    # Don't crash the bot, just log the error

COLORS = {
    'red': 0xFF0066,
    'green': 0x00FF7F,
    'blue': 0x5865F2,
    'yellow': 0xFFD700,
    'purple': 0x800080,
    'pink': 0xFF69B4,
    'orange': 0xFFAA00
}

EMOJIS = {
    'wave': '👋',
    'trophy': '🏆',
    'party': '🎉',
    'chart': '📊',
    'arrow_up': '⬆️', 
    'arrow_down': '⬇️',
    'gift': '🎁',
    'tada': '🎊',
    'ticket': '🎫',
    'check': '✅',
    'cross': '❌',
    'warning': '⚠️'
}

TICKET_CHANNEL_ID = "1384085106561515560"

class GiveawayModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Create Giveaway")
        
        self.duration = discord.ui.TextInput(
            label="Duration *",
            placeholder="Ex: 10 minutes",
            required=True,
            max_length=50
        )
        
        self.winners = discord.ui.TextInput(
            label="Number Of Winners *",
            placeholder="1",
            required=True,
            max_length=2
        )
        
        self.prize = discord.ui.TextInput(
            label="Prize *",
            placeholder="Enter the prize",
            required=True,
            max_length=200
        )
        
        self.description = discord.ui.TextInput(
            label="Description",
            placeholder="Optional description for the giveaway",
            required=False,
            max_length=500,
            style=discord.TextStyle.paragraph
        )
        
        self.add_item(self.duration)
        self.add_item(self.winners)
        self.add_item(self.prize)
        self.add_item(self.description)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            # Parse winners
            try:
                winner_count = int(self.winners.value)
                if winner_count < 1 or winner_count > 20:
                    await interaction.response.send_message("❌ Number of winners must be between 1 and 20!", ephemeral=True)
                    return
            except ValueError:
                await interaction.response.send_message("❌ Please enter a valid number for winners!", ephemeral=True)
                return
            
            # Parse duration with better parsing
            duration_str = self.duration.value.lower().strip()
            duration_seconds = 0
            
            # Support various formats: "10 minutes", "1 hour", "2 days", "30m", "1h", "2d"
            if 'minute' in duration_str or 'm' in duration_str:
                try:
                    # Extract number from strings like "10 minutes" or "30m"
                    import re
                    number = re.findall(r'\d+', duration_str)[0]
                    duration_seconds = int(number) * 60
                except:
                    await interaction.response.send_message("❌ Invalid duration format! Use format like: 10 minutes, 1 hour, 2 days", ephemeral=True)
                    return
            elif 'hour' in duration_str or 'h' in duration_str:
                try:
                    import re
                    number = re.findall(r'\d+', duration_str)[0]
                    duration_seconds = int(number) * 3600
                except:
                    await interaction.response.send_message("❌ Invalid duration format! Use format like: 10 minutes, 1 hour, 2 days", ephemeral=True)
                    return
            elif 'day' in duration_str or 'd' in duration_str:
                try:
                    import re
                    number = re.findall(r'\d+', duration_str)[0]
                    duration_seconds = int(number) * 86400
                except:
                    await interaction.response.send_message("❌ Invalid duration format! Use format like: 10 minutes, 1 hour, 2 days", ephemeral=True)
                    return
            else:
                await interaction.response.send_message("❌ Invalid duration format! Use format like: 10 minutes, 1 hour, 2 days", ephemeral=True)
                return
            
            if duration_seconds < 60:  # Minimum 1 minute
                await interaction.response.send_message("❌ Giveaway duration must be at least 1 minute!", ephemeral=True)
                return
            
            # Create giveaway
            end_time = datetime.now(timezone.utc) + timedelta(seconds=duration_seconds)
            end_time_str = end_time.isoformat()
            
            giveaway_id = await db.create_giveaway(
                interaction.guild.id,
                interaction.user.id,
                self.prize.value,
                winner_count,
                end_time_str
            )
            
            # Create giveaway embed matching the image exactly
            embed = discord.Embed(
                title="",
                description=f"**{self.prize.value}**",
                color=COLORS['red']
            )
            
            embed.add_field(
                name="Hosted by:",
                value=f"@{interaction.user.display_name}",
                inline=True
            )
            embed.add_field(
                name="Entries:",
                value="0",
                inline=True
            )
            embed.add_field(
                name="Winners:",
                value=str(winner_count),
                inline=True
            )
            embed.add_field(
                name="Time:",
                value=f"<t:{int(end_time.timestamp())}:R>",
                inline=True
            )
            
            # Add pink side bar like in the image
            embed.set_author(name="🎉 GIVEAWAY")
            
            # Create enter button
            view = GiveawayView(giveaway_id)
            
            await interaction.response.send_message(embed=embed, view=view)
            
            # Get the message and update database
            message = await interaction.original_response()
            await db.update_giveaway_message(giveaway_id, message.id, interaction.channel.id)
            
        except Exception as e:
            print(f"Error in giveaway modal: {e}")
            try:
                await interaction.response.send_message("❌ An error occurred while creating the giveaway!", ephemeral=True)
            except:
                await interaction.followup.send("❌ An error occurred while creating the giveaway!", ephemeral=True)

class LeaveGiveawayView(discord.ui.View):
    def __init__(self, giveaway_id):
        super().__init__(timeout=300)  # 5 minute timeout
        self.giveaway_id = giveaway_id

    @discord.ui.button(label="Leave Giveaway", style=discord.ButtonStyle.secondary)
    async def leave_giveaway(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            # Remove user from giveaway
            success = await db.remove_giveaway_entry(self.giveaway_id, interaction.user.id)
            if success:
                await interaction.response.send_message("You have left the giveaway!", ephemeral=True)
                
                # Update the original giveaway message with new entry count
                giveaway = await db.get_giveaway(self.giveaway_id)
                if giveaway and giveaway['message_id']:
                    try:
                        channel = interaction.guild.get_channel(giveaway['channel_id'])
                        if channel:
                            message = await channel.fetch_message(giveaway['message_id'])
                            entry_count = await db.get_giveaway_entry_count(self.giveaway_id)
                            
                            embed = message.embeds[0]
                            # Update entries field
                            for i, field in enumerate(embed.fields):
                                if field.name == "Entries:":
                                    embed.set_field_at(i, name="Entries:", value=str(entry_count), inline=True)
                                    break
                            
                            await message.edit(embed=embed, view=GiveawayView(self.giveaway_id))
                    except:
                        pass  # Message might be deleted or inaccessible
            else:
                await interaction.response.send_message("❌ Failed to leave the giveaway!", ephemeral=True)
        except Exception as e:
            print(f"Error leaving giveaway: {e}")
            await interaction.response.send_message("❌ An error occurred!", ephemeral=True)

class GiveawayView(discord.ui.View):
    def __init__(self, giveaway_id):
        super().__init__(timeout=None)
        self.giveaway_id = giveaway_id

    @discord.ui.button(label="🎊 Enter Giveaway", style=discord.ButtonStyle.primary)
    async def enter_giveaway(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            # Check if giveaway is still active
            giveaway = await db.get_giveaway(self.giveaway_id)
            if not giveaway or giveaway['status'] != 'active':
                await interaction.response.send_message(f"{EMOJIS['warning']} This giveaway has already ended!", ephemeral=True)
                return
            
            # Check if user is already entered
            is_entered = await db.is_user_entered(self.giveaway_id, interaction.user.id)
            
            if is_entered:
                # User wants to leave - show leave message exactly like in image
                view = LeaveGiveawayView(self.giveaway_id)
                embed = discord.Embed(
                    title="You have already entered this giveaway!",
                    description="",
                    color=COLORS['red']
                )
                await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            else:
                # User wants to enter
                success = await db.add_giveaway_entry(self.giveaway_id, interaction.user.id, interaction.guild.id)
                if success:
                    await interaction.response.send_message("You have entered the giveaway! Good luck!", ephemeral=True)
                    
                    # Update embed with new entry count
                    entry_count = await db.get_giveaway_entry_count(self.giveaway_id)
                    embed = interaction.message.embeds[0]
                    
                    # Update entries field
                    for i, field in enumerate(embed.fields):
                        if field.name == "Entries:":
                            embed.set_field_at(i, name="Entries:", value=str(entry_count), inline=True)
                            break
                    
                    await interaction.edit_original_response(embed=embed, view=self)
                else:
                    await interaction.response.send_message("❌ Failed to enter the giveaway!", ephemeral=True)
                    
        except Exception as e:
            print(f"Error in giveaway button: {e}")
            await interaction.response.send_message("❌ An error occurred!", ephemeral=True)

class InviteBot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = db
        self.invite_cache = {}  # guild_id -> {code: uses}
        self.check_giveaways.start()

    def cog_unload(self):
        self.check_giveaways.cancel()

    async def cache_invites(self, guild):
        try:
            invites = await guild.invites()
            self.invite_cache[guild.id] = {i.code: i.uses for i in invites}
            for inv in invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)
        except discord.Forbidden:
            print(f"No permission to view invites in {guild.name}")

    @tasks.loop(minutes=1)
    async def check_giveaways(self):
        """Check for ended giveaways and announce winners"""
        try:
            for guild in self.bot.guilds:
                active_giveaways = await self.db.get_active_giveaways(guild.id)
                
                for giveaway in active_giveaways:
                    end_time = datetime.fromisoformat(giveaway['end_time'])
                    
                    if datetime.now(timezone.utc) >= end_time:
                        # Giveaway has ended
                        await self.end_giveaway_process(giveaway)
                        
        except Exception as e:
            print(f"Error checking giveaways: {e}")

    async def end_giveaway_process(self, giveaway):
        """Process ending a giveaway"""
        try:
            # Mark as ended
            await self.db.end_giveaway(giveaway['id'])
            
            # Get entries
            entries = await self.db.get_giveaway_entries(giveaway['id'])
            
            # Get channel and message
            channel = self.bot.get_channel(giveaway['channel_id'])
            if not channel:
                return
                
            try:
                message = await channel.fetch_message(giveaway['message_id'])
            except:
                return
            
            if len(entries) == 0:
                # No entries
                embed = discord.Embed(
                    title=f"{EMOJIS['gift']} Giveaway Ended",
                    description=f"**{giveaway['prize']}**\n\nNo one entered this giveaway!",
                    color=COLORS['red']
                )
                embed.add_field(name="Hosted by:", value=f"<@{giveaway['host_id']}>", inline=False)
                
                # Remove view
                await message.edit(embed=embed, view=None)
                return
            
            # Select winners
            winner_count = min(giveaway['winners'], len(entries))
            winners = random.sample(entries, winner_count)
            
            # Ping winners first
            winner_mentions = ' '.join([f"<@{winner}>" for winner in winners])
            await channel.send(f"{EMOJIS['party']} {winner_mentions}")
            
            # Create congratulations embed
            embed = discord.Embed(
                title=f"{EMOJIS['party']} Congratulations!",
                color=COLORS['red']
            )
            
            embed.add_field(name="Prize:", value=f"{giveaway['prize']} each", inline=False)
            embed.add_field(name="Winner(s):", value=winner_mentions, inline=False)
            embed.add_field(name="Hosted by:", value=f"<@{giveaway['host_id']}>", inline=False)
            
            embed.add_field(name="", value="—" * 25, inline=False)
            embed.add_field(name="", value=f"• Open a ticket in {EMOJIS['ticket']} | <#{TICKET_CHANNEL_ID}>\n• Please take a screenshot of this message and send it in your claim ticket!", inline=False)
            
            await channel.send(embed=embed)
            
            # Update original message
            original_embed = discord.Embed(
                title=f"{EMOJIS['gift']} **GIVEAWAY ENDED**",
                description=f"**{giveaway['prize']}**",
                color=COLORS['red']
            )
            
            original_embed.add_field(name="Winner(s):", value=winner_mentions, inline=False)
            original_embed.add_field(name="Hosted by:", value=f"<@{giveaway['host_id']}>", inline=False)
            
            await message.edit(embed=original_embed, view=None)
            
        except Exception as e:
            print(f"Error ending giveaway: {e}")

    @commands.Cog.listener()
    async def on_ready(self):
        print(f"Bot ready: {self.bot.user} (ID: {self.bot.user.id})")
        await self.db.create_tables()
        
        # Add persistent views for existing giveaways
        # Note: Views with None IDs are handled by the custom_id matching
        
        # Cache invites for all guilds and upsert codes
        for g in self.bot.guilds:
            await self.cache_invites(g)
        # sync commands
        try:
            await self.bot.tree.sync()
            print("Slash commands synced")
        except Exception as e:
            print("Failed to sync:", e)

    @commands.Cog.listener()
    async def on_disconnect(self):
        print("Bot disconnected, will attempt to reconnect...")

    @commands.Cog.listener()
    async def on_resumed(self):
        print("Bot connection resumed")

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await self.cache_invites(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {})[invite.code] = invite.uses
        await self.db.upsert_invite_code(invite.code, invite.guild.id, invite.inviter.id if invite.inviter else None, invite.uses, invite.max_uses)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        self.invite_cache.setdefault(invite.guild.id, {}).pop(invite.code, None)
        # we keep DB record for historical reasons

    @commands.Cog.listener()
    async def on_member_join(self, member):
        guild = member.guild
        try:
            current_invites = await guild.invites()
            current_map = {i.code: i.uses for i in current_invites}

            if guild.id not in self.invite_cache:
                await self.cache_invites(guild)

            used = None
            for inv in current_invites:
                old = self.invite_cache.get(guild.id, {}).get(inv.code, 0)
                if inv.uses > old:
                    used = inv
                    break

            # update cache and DB codes
            self.invite_cache[guild.id] = current_map
            for inv in current_invites:
                inviter_id = inv.inviter.id if inv.inviter else None
                await self.db.upsert_invite_code(inv.code, guild.id, inviter_id, inv.uses, inv.max_uses)

            if used and used.inviter:
                inviter = used.inviter
                
                # Enhanced fake detection logic
                account_age = datetime.now(timezone.utc) - member.created_at
                is_self = (inviter.id == member.id)  # Self-invite
                is_new = (account_age < timedelta(days=7))  # New account
                
                # Check if this user was previously invited and left (rejoining)
                was_previously_invited = await self.db.check_previous_invite_relationship(guild.id, inviter.id, member.id)
                
                if is_self or is_new:
                    # Mark as fake invite for self-invites or new accounts
                    await self.db.add_fake_invite(inviter.id, guild.id, member.id)
                elif was_previously_invited:
                    # This is a rejoiner - count as regular invite but the left count will balance it out
                    await self.db.add_invite(inviter.id, guild.id, member.id)
                else:
                    # Valid new invite
                    await self.db.add_invite(inviter.id, guild.id, member.id)
                
                # Send welcome message
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        account_age = datetime.now(timezone.utc) - member.created_at
                        account_age_days = account_age.days
                        
                        # Build welcome message
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!\nInvited by: {inviter.mention}"
                        
                        # Add warning for new accounts (< 7 days)
                        if account_age_days < 7:
                            description += f"\n⚠️ Account is new (< {account_age_days} days old) — counted as a fake invite."
                        
                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
            else:
                # Unknown inviter - could be vanity URL or direct join
                ch_id = await self.db.get_welcome_channel(guild.id)
                if ch_id:
                    ch = guild.get_channel(ch_id)
                    if ch:
                        description = f"Welcome to **{guild.name}**,\n{member.mention}!"
                        embed = discord.Embed(title=f"{EMOJIS['wave']} Welcome!", description=description, color=COLORS['red'])
                        embed.add_field(name="", value=f"Member #{guild.member_count}", inline=False)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await ch.send(embed=embed)
        except Exception as e:
            print("on_member_join error:", e)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        """Log channel updates to mod logs"""
        try:
            mod_log_channel_id = await self.db.get_mod_log_channel(after.guild.id)
            if not mod_log_channel_id:
                return
                
            mod_channel = after.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return
            
            changes = []
            
            # Check for name changes
            if before.name != after.name:
                changes.append(f"Name changed: #{before.name} -> #{after.name}")
            
            # Check for permission changes
            if before.overwrites != after.overwrites:
                # Find which role/user had permission changes
                before_perms = set(before.overwrites.keys())
                after_perms = set(after.overwrites.keys())
                
                # New overwrites
                for target in after_perms - before_perms:
                    if isinstance(target, discord.Role):
                        changes.append(f"Permissions changed for {target.mention}:")
                        perms = after.overwrites[target]
                        if perms.add_reactions:
                            changes.append("• Add Reactions")
                
                # Modified overwrites
                for target in before_perms & after_perms:
                    before_overwrite = before.overwrites[target]
                    after_overwrite = after.overwrites[target]
                    if before_overwrite != after_overwrite:
                        changes.append(f"Permissions changed for {target.mention}:")
                        # Check specific permission changes
                        if before_overwrite.add_reactions != after_overwrite.add_reactions:
                            if after_overwrite.add_reactions:
                                changes.append("• Add Reactions")
            
            if changes:
                description = f"# {after.mention} was changed:\n\n" + "\n".join(changes)
                description += f"\n\nID: {after.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"
                
                embed = discord.Embed(
                    title="Channel Updated",
                    description=description,
                    color=0x00FF00,  # Green color like in image
                    timestamp=datetime.now(timezone.utc)
                )
                await mod_channel.send(embed=embed)
                
        except Exception as e:
            print("on_guild_channel_update error:", e)

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        """Log message deletions to mod logs"""
        try:
            if message.author.bot:
                return
                
            mod_log_channel_id = await self.db.get_mod_log_channel(message.guild.id)
            if not mod_log_channel_id:
                return
                
            mod_channel = message.guild.get_channel(mod_log_channel_id)
            if not mod_channel:
                return
            
            # Get message content (truncate if too long)
            content = message.content[:100] if message.content else "No content"
            if len(message.content) > 100:
                content += "..."
            
            description = f"Message sent by {message.author.mention} Deleted in {message.channel.mention}\n{content}\n\nAuthor: {message.author.id} | Message ID: {message.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}"
            
            embed = discord.Embed(
                title="",
                description=description,
                color=0xFF4500,  # Orange color like in image
                timestamp=datetime.now(timezone.utc)
            )
            embed.set_author(name=message.author.name, icon_url=message.author.display_avatar.url)
            await mod_channel.send(embed=embed)
            
        except Exception as e:
            print("on_message_delete error:", e)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        """Handle reactions to giveaway messages"""
        try:
            # Ignore bot reactions
            if payload.user_id == self.bot.user.id:
                return
            
            # Check if this is a giveaway message
            giveaway = await self.db.get_giveaway_by_message(payload.message_id)
            if not giveaway:
                return
            
            # If giveaway has ended, send warning
            if giveaway['status'] != 'active':
                channel = self.bot.get_channel(payload.channel_id)
                if channel:
                    user = self.bot.get_user(payload.user_id)
                    if user:
                        await channel.send(f"{EMOJIS['warning']} {user.mention} This giveaway has already ended!", delete_after=10)
                    
                    # Remove the reaction
                    try:
                        message = await channel.fetch_message(payload.message_id)
                        await message.remove_reaction(payload.emoji, user)
                    except:
                        pass
                        
        except Exception as e:
            print(f"Error in reaction handler: {e}")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        try:
            await self.db.handle_member_leave(member.guild.id, member.id)
            
            # Send mod log for member leave
            mod_log_channel_id = await self.db.get_mod_log_channel(member.guild.id)
            if mod_log_channel_id:
                mod_channel = member.guild.get_channel(mod_log_channel_id)
                if mod_channel:
                    embed = discord.Embed(
                        title="Member Left",
                        description=f"{member.mention} {member.name}\n\nID: {member.id} • {datetime.now().strftime('%m/%d/%y, %I:%M %p')}",
                        color=0xFF0000,  # Red color like in image
                        timestamp=datetime.now(timezone.utc)
                    )
                    embed.set_author(name=member.name, icon_url=member.display_avatar.url)
                    await mod_channel.send(embed=embed)
        except Exception as e:
            print("on_member_remove error:", e)

    # -------------------- /invites command (preserve original formatting) --------------------
    @app_commands.command(name="invites", description="Check invite statistics for a user")
    @app_commands.describe(user="The user to check invites for (optional)")
    async def invites(self, interaction: discord.Interaction, user: discord.Member = None):
        if user is None:
            user = interaction.user
        
        stats = await self.db.get_user_invites(user.id, interaction.guild.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['chart']} Invite Stats for {user.display_name}",
            color=COLORS['blue']
        )
        
        embed.add_field(name=f"{EMOJIS['arrow_up']} Total Invites", value=str(stats['total']), inline=True)
        embed.add_field(name=f"{EMOJIS['arrow_down']} Left", value=str(stats['left']), inline=True)
        embed.add_field(name=f"{EMOJIS['cross']} Fake", value=str(stats['fake']), inline=True)
        embed.add_field(name=f"{EMOJIS['gift']} Bonus", value=str(stats['bonus']), inline=True)
        embed.add_field(name=f"{EMOJIS['trophy']} Claims", value=str(stats['claimed']), inline=True)
        embed.add_field(name=f"{EMOJIS['tada']} Net Invites", value=str(stats['net']), inline=True)
        
        embed.set_thumbnail(url=user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="claimcheck", description="Check your claim status")
    async def claimcheck(self, interaction: discord.Interaction):
        stats = await self.db.get_user_invites(interaction.user.id, interaction.guild.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['trophy']} Claim Status for {interaction.user.display_name}",
            color=COLORS['green']
        )
        
        embed.add_field(name="Net Invites", value=str(stats['net']), inline=True)
        embed.add_field(name="Claims Used", value=str(stats['claimed']), inline=True)
        embed.add_field(name="Available Claims", value=str(max(0, stats['net'] - stats['claimed'])), inline=True)
        
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="addclaims", description="Add claims to a user")
    @app_commands.describe(user="The user to add claims to", amount="Amount of claims to add")
    @commands.has_permissions(manage_guild=True)
    async def addclaims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        if amount <= 0:
            await interaction.response.send_message("❌ Amount must be positive!", ephemeral=True)
            return
            
        await self.db.add_claims(user.id, interaction.guild.id, amount)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Claims Added",
            description=f"Added {amount} claims to {user.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="removeclaims", description="Remove claims from a user")
    @app_commands.describe(user="The user to remove claims from", amount="Amount of claims to remove")
    @commands.has_permissions(manage_guild=True)
    async def removeclaims(self, interaction: discord.Interaction, user: discord.Member, amount: int):
        if amount <= 0:
            await interaction.response.send_message("❌ Amount must be positive!", ephemeral=True)
            return
            
        await self.db.remove_claims(user.id, interaction.guild.id, amount)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Claims Removed",
            description=f"Removed {amount} claims from {user.mention}",
            color=COLORS['red']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="leaderboard", description="View the invite leaderboard")
    async def leaderboard(self, interaction: discord.Interaction):
        leaderboard = await self.db.get_invite_leaderboard(interaction.guild.id, 10)
        
        if not leaderboard:
            embed = discord.Embed(
                title=f"{EMOJIS['trophy']} Invite Leaderboard",
                description="No invite data available yet!",
                color=COLORS['blue']
            )
            await interaction.response.send_message(embed=embed)
            return
        
        embed = discord.Embed(
            title=f"{EMOJIS['trophy']} Invite Leaderboard",
            color=COLORS['blue']
        )
        
        leaderboard_text = ""
        for i, entry in enumerate(leaderboard, 1):
            user = interaction.guild.get_member(entry['user_id'])
            if user:
                if i == 1:
                    emoji = "🥇"
                elif i == 2:
                    emoji = "🥈"
                elif i == 3:
                    emoji = "🥉"
                else:
                    emoji = f"{i}."
                
                leaderboard_text += f"{emoji} **{user.display_name}** - {entry['net']} invites\n"
        
        embed.description = leaderboard_text
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="syncinvites", description="Sync historical invite data (Admin only)")
    @commands.has_permissions(administrator=True)
    async def syncinvites(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        try:
            invites = await interaction.guild.invites()
            invite_data = {}
            
            for invite in invites:
                if invite.inviter:
                    invite_data[invite.code] = {
                        'inviter_id': invite.inviter.id,
                        'uses': invite.uses,
                        'max_uses': invite.max_uses
                    }
            
            await self.db.sync_historical_invites(interaction.guild.id, invite_data)
            
            embed = discord.Embed(
                title=f"{EMOJIS['check']} Invites Synced",
                description=f"Successfully synced {len(invite_data)} invite codes with historical data.",
                color=COLORS['green']
            )
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            print(f"Sync error: {e}")
            embed = discord.Embed(
                title=f"{EMOJIS['cross']} Sync Failed",
                description="Failed to sync invite data. Please try again.",
                color=COLORS['red']
            )
            await interaction.followup.send(embed=embed)

    # -------------------- Staff Management Commands --------------------
    @app_commands.command(name="promote", description="Promote a user to staff")
    @app_commands.describe(user="User to promote", role="Role to give them")
    @commands.has_permissions(manage_roles=True)
    async def promote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        try:
            await user.add_roles(role)
            
            embed = discord.Embed(
                title=f"{EMOJIS['arrow_up']} User Promoted",
                description=f"{user.mention} has been promoted to {role.mention}",
                color=COLORS['green']
            )
            await interaction.response.send_message(embed=embed)
            
            # Log to staff channel
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    log_embed = discord.Embed(
                        title="Staff Promotion",
                        description=f"{user.mention} promoted to {role.mention} by {interaction.user.mention}",
                        color=COLORS['green'],
                        timestamp=datetime.now(timezone.utc)
                    )
                    await staff_channel.send(embed=log_embed)
                    
        except discord.Forbidden:
            await interaction.response.send_message("❌ I don't have permission to manage this role!", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ An error occurred: {str(e)}", ephemeral=True)

    @app_commands.command(name="demote", description="Demote a staff member")
    @app_commands.describe(user="User to demote", role="Role to remove from them")
    @commands.has_permissions(manage_roles=True)
    async def demote(self, interaction: discord.Interaction, user: discord.Member, role: discord.Role):
        try:
            await user.remove_roles(role)
            
            embed = discord.Embed(
                title=f"{EMOJIS['arrow_down']} User Demoted",
                description=f"{user.mention} has been demoted from {role.mention}",
                color=COLORS['red']
            )
            await interaction.response.send_message(embed=embed)
            
            # Log to staff channel
            staff_log_id = await self.db.get_staff_log_channel(interaction.guild.id)
            if staff_log_id:
                staff_channel = interaction.guild.get_channel(staff_log_id)
                if staff_channel:
                    log_embed = discord.Embed(
                        title="Staff Demotion",
                        description=f"{user.mention} demoted from {role.mention} by {interaction.user.mention}",
                        color=COLORS['red'],
                        timestamp=datetime.now(timezone.utc)
                    )
                    await staff_channel.send(embed=log_embed)
                    
        except discord.Forbidden:
            await interaction.response.send_message("❌ I don't have permission to manage this role!", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ An error occurred: {str(e)}", ephemeral=True)

    @app_commands.command(name="setstafflog", description="Set the staff log channel")
    @app_commands.describe(channel="Channel for staff logs")
    @commands.has_permissions(administrator=True)
    async def setstafflog(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await self.db.set_staff_log_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Staff Log Channel Set",
            description=f"Staff logs will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    # -------------------- Enhanced Giveaway Commands --------------------
    @app_commands.command(name="gcreate", description="Create a new giveaway")
    @commands.has_permissions(manage_messages=True)
    async def gcreate(self, interaction: discord.Interaction):
        """Create a giveaway using a modal form"""
        modal = GiveawayModal()
        await interaction.response.send_modal(modal)

    @app_commands.command(name="glist", description="List active giveaways")
    async def glist(self, interaction: discord.Interaction):
        active_giveaways = await self.db.get_active_giveaways(interaction.guild.id)
        
        if not active_giveaways:
            embed = discord.Embed(
                title=f"{EMOJIS['gift']} Active Giveaways",
                description="No active giveaways in this server!",
                color=COLORS['red']
            )
            await interaction.response.send_message(embed=embed)
            return
        
        embed = discord.Embed(
            title=f"{EMOJIS['gift']} Active Giveaways",
            color=COLORS['red']
        )
        
        for giveaway in active_giveaways:
            end_time = datetime.fromisoformat(giveaway['end_time'])
            entry_count = await self.db.get_giveaway_entry_count(giveaway['id'])
            
            embed.add_field(
                name=f"🎁 {giveaway['prize']}",
                value=f"Entries: {entry_count}\nWinners: {giveaway['winners']}\nEnds: <t:{int(end_time.timestamp())}:R>\nHost: <@{giveaway['host_id']}>",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="gend", description="End a giveaway early")
    @app_commands.describe(giveaway_id="ID of the giveaway to end")
    @commands.has_permissions(manage_messages=True)
    async def gend(self, interaction: discord.Interaction, giveaway_id: int):
        giveaway = await self.db.get_giveaway(giveaway_id)
        
        if not giveaway:
            await interaction.response.send_message("❌ Giveaway not found!", ephemeral=True)
            return
        
        if giveaway['guild_id'] != interaction.guild.id:
            await interaction.response.send_message("❌ That giveaway is not in this server!", ephemeral=True)
            return
        
        if giveaway['status'] != 'active':
            await interaction.response.send_message("❌ That giveaway is already ended!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        # End the giveaway
        await self.end_giveaway_process(giveaway)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Giveaway Ended",
            description=f"Successfully ended giveaway: **{giveaway['prize']}**",
            color=COLORS['green']
        )
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="greroll", description="Reroll winners for an ended giveaway")
    @app_commands.describe(giveaway_id="ID of the giveaway to reroll")
    @commands.has_permissions(manage_messages=True)
    async def greroll(self, interaction: discord.Interaction, giveaway_id: int):
        giveaway = await self.db.get_giveaway(giveaway_id)
        
        if not giveaway:
            await interaction.response.send_message("❌ Giveaway not found!", ephemeral=True)
            return
        
        if giveaway['guild_id'] != interaction.guild.id:
            await interaction.response.send_message("❌ That giveaway is not in this server!", ephemeral=True)
            return
        
        if giveaway['status'] != 'ended':
            await interaction.response.send_message("❌ That giveaway is not ended yet!", ephemeral=True)
            return
        
        # Get entries
        entries = await self.db.get_giveaway_entries(giveaway['id'])
        
        if len(entries) == 0:
            await interaction.response.send_message("❌ No entries found for this giveaway!", ephemeral=True)
            return
        
        # Select new winners
        winner_count = min(giveaway['winners'], len(entries))
        winners = random.sample(entries, winner_count)
        
        # Ping winners first
        winner_mentions = ' '.join([f"<@{winner}>" for winner in winners])
        await interaction.response.send_message(f"{EMOJIS['party']} **REROLL** {winner_mentions}")
        
        # Create reroll congratulations embed
        embed = discord.Embed(
            title=f"{EMOJIS['party']} Congratulations! (Reroll)",
            color=COLORS['red']
        )
        
        embed.add_field(name="Prize:", value=f"{giveaway['prize']} each", inline=False)
        embed.add_field(name="Winner(s):", value=winner_mentions, inline=False)
        embed.add_field(name="Hosted by:", value=f"<@{giveaway['host_id']}>", inline=False)
        
        embed.add_field(name="", value="—" * 25, inline=False)
        embed.add_field(name="", value=f"• Open a ticket in {EMOJIS['ticket']} | <#{TICKET_LINK.split('/')[-1]}>\n• Please take a screenshot of this message and send it in your claim ticket!", inline=False)
        
        await interaction.followup.send(embed=embed)

    # -------------------- Configuration Commands --------------------
    @app_commands.command(name="setwelcome", description="Set the welcome channel")
    @app_commands.describe(channel="Channel for welcome messages")
    @commands.has_permissions(administrator=True)
    async def setwelcome(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await self.db.set_welcome_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Welcome Channel Set",
            description=f"Welcome messages will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setmodlogs", description="Set the mod log channel")
    @app_commands.describe(channel="Channel for moderation logs")
    @commands.has_permissions(administrator=True)
    async def setmodlogs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await self.db.set_mod_log_channel(interaction.guild.id, channel.id)
        
        embed = discord.Embed(
            title=f"{EMOJIS['check']} Mod Log Channel Set",
            description=f"Moderation logs will now be sent to {channel.mention}",
            color=COLORS['green']
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        latency = round(self.bot.latency * 1000)
        embed = discord.Embed(
            title="🏓 Pong!",
            description=f"Bot latency: {latency}ms",
            color=COLORS['blue']
        )
        await interaction.response.send_message(embed=embed)

# Add cog and run bot
async def main():
    async with bot:
        await bot.add_cog(InviteBot(bot))
        await bot.start(DISCORD_TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot stopped by user")
    except Exception as e:
        print(f"Bot crashed: {e}")
