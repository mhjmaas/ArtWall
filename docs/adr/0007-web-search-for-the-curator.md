# The Curator can search the web, and Artwall checks what it takes from there

> **Status:** Accepted, with ticket #73. It replaces the rule from #50 that the Curator has no free web search. Since 2026-12-24, `name_web_work` takes each value, its page, and its quote as inputs of their own, because a program cannot make a nested one, and the tools compare pictures with the work of the task by themselves. What to do with a lead is told by the task that curates, and no longer by the tool.

Many works, such as sketches and prints, are in no museum's collection, while a web search finds them at once, with a picture. So the Curator gets a web search as its last way to find a work. It is off until a user sets it up, with a free key of [Tavily](https://tavily.com) or the address of their own [SearXNG](https://docs.searxng.org).

The Curator is free in how it searches, what it reads, and which title is right. Artwall decides which addresses are opened, how much is searched, whether a picture is the same, and what counts as proof.

## How it works

Web search adds three tools to the task that curates:

1. `search_web` searches, compares the pictures it finds with the user's, and returns leads. A lead is a page or a picture, and never a match by itself.
2. `read_web_page` returns the text of a lead's page and the captions of its pictures, and tells which of them shows the user's work.
3. `name_web_work` is how the Curator says what the work is: a title, and an artist and year when a page tells them. Each comes with the page and the exact words that say so. Artwall checks that those words are on that page, and returns a reference like that of any other result.

The Curator then saves with `save_details` and that reference, so every rule for a match holds for the web too.

**While web search is off, the Curator does not know that it exists.** Its instructions, its tools, and what they answer are the same as without this feature.

## What confirms a match from the web

Artwall has to recognize the work in the picture, as for every source (#72). That proves the picture and not the title: in a trial, a page called "Holly" also showed the user's vase, and one called "The Dream" showed "The Sleeping Gypsy". So the title also needs one of these:

- it is in the caption of the picture in which Artwall recognized the work
- it is the title in the user's file name
- another website, where Artwall recognized the work too, gives the same title

Otherwise the match is saved as "Match not confirmed". Works that few people know are often on only one site, so refusing them would lose what this feature is for.

This does not prove that a website is right. Shops copy each other, so two can agree and both be wrong.

## Why these two services

- **Tavily** needs only a key, is free for 1,000 searches a month without a card, and returns the text of ten pages and their pictures with one search.
- **SearXNG** is free, runs at home, and finds pictures together with the pages they are on.

On 2026-12-23, both were tried with 15 works from a real collection, by comparing pictures as Artwall does. Tavily found the work for all 15, and SearXNG for 12. In an earlier trial with 25 works, SearXNG found 23. Most of these works are well known, so sketches may do worse.

## Safety

- The model never gives Artwall an address. It names leads by their references, so a page cannot make it send anything to an address of its choice.
- Artwall opens no address from the web that leads into the home network, also not after a redirect.
- Text from pages is shortened and handed over as data. The worst that a page can do is a wrong detail on the one work of the task, and never on what a user filled in.
- The sandbox of Code Mode does not help here: it keeps the model's program from files and the network, but the text of a page still reaches the model.

## Considered options

- **Tavily or Exa through Pydantic AI:** their tools return no pictures, which are what proves a match.
- **The web search of the model's own provider:** most local model servers have none, and it returns no pictures either.
- **SearXNG as a source of the user's own (#48):** possible without new code, but a match would save the name of a web page as the title of the work.
- **A separate agent that searches the web:** it takes more requests to the model, which is slow on a local one, and the check in `name_web_work` already gives a fixed form.
- **`ToolBudgets` of the Pydantic AI Harness for the limits:** it counts calls, but an answer that Artwall still has costs nothing, and the limit for a month has to survive a restart.
- **Prompt Injection Defender of the Pydantic AI Harness:** left out for now. It finds known patterns, does not look at text in pictures, and does not replace the limits above.
- **Brave Search:** returns pictures with their pages, but asks for a credit card. It fits behind the same interface if Tavily disappoints.
- **Google Cloud Vision:** searches by the picture itself, which suits files whose name tells nothing. It would send the user's art to Google, so it needs a decision of its own.

## Consequences

- The artist, the title, and other words that the Curator searches for go to Tavily, or to the search engines that the user's SearXNG asks. The user's pictures never do. The setup says so.
- Websites are slow, refuse Artwall, or change. A site that does not answer is skipped and never holds up the others.
- Artwall counts the searches itself. Tavily's own count still said 0 for a key right after 16 searches.
