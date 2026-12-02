"""A Discord bot that answers from the live web, reads pages and opens datasets, with SpecStream.

    python bot.py

Discord wants each interaction answered within 3 seconds, so every command defers at once ("thinking"), runs the
SpecStream call off the event loop, then sends its follow up with mentions turned off.
"""
from __future__ import annotations

import asyncio
import os

import discord
from discord import app_commands

import research

NO_PINGS = discord.AllowedMentions.none()


class SpecStreamBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.none(), allowed_mentions=NO_PINGS)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        self.tree.add_command(search_command)
        self.tree.add_command(read_command)
        self.tree.add_command(dataset_command)
        guild = os.environ.get("DISCORD_GUILD_ID")
        if guild:  # a test server gets the commands at once; a global sync can take up to an hour
            self.tree.copy_global_to(guild=discord.Object(id=int(guild)))
            await self.tree.sync(guild=discord.Object(id=int(guild)))
        else:
            await self.tree.sync()


async def reply(interaction: discord.Interaction, make, *args) -> None:
    await interaction.response.defer(thinking=True)
    shown = await asyncio.to_thread(make, *args)
    await interaction.followup.send(embed=discord.Embed.from_dict(shown), allowed_mentions=NO_PINGS)


@app_commands.command(name="search", description="Ask the live web; get the answer with its source")
@app_commands.describe(question="Your question, in plain words")
async def search_command(interaction: discord.Interaction, question: app_commands.Range[str, 1, 2000]) -> None:
    await reply(interaction, research.search, question)


@app_commands.command(name="read", description="Read a page or PDF as clean text")
@app_commands.describe(url="The page's full address", question="Optional: show only the passages that answer this")
async def read_command(interaction: discord.Interaction, url: str, question: str = "") -> None:
    await reply(interaction, research.read, url, question)


@app_commands.command(name="dataset", description="Find a ready dataset, or open one by its /data/ path")
@app_commands.describe(words="Words such as: federal grants health. Or a path such as /data/grants")
async def dataset_command(interaction: discord.Interaction, words: app_commands.Range[str, 1, 200]) -> None:
    await reply(interaction, research.dataset, words)


def main() -> None:
    SpecStreamBot().run(os.environ["DISCORD_BOT_TOKEN"])


if __name__ == "__main__":
    main()
