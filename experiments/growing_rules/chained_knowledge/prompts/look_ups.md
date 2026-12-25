Before your final answer you may look things up, at most {look_ups} look-ups in all. Several can go into one reply, which is then exactly one JSON object {{"look_ups": [<look-ups>]}}. The look-ups:

- {{"look_up": "stations", "stations": [7, 12]}} shows the pages of these stations; all pages in one such list count as one look-up
- {{"look_up": "everywhere"}} shows the page with what holds at all stations
- {{"look_up": "names", "names": ["willow"], "stations": [7, 12]}} shows every entry with one of these names at these stations and at all stations; without "stations" from anywhere
- {{"look_up": "entries", "entries": [12, 480]}} shows these entries
- {{"look_up": "search", "words": ["white", "squeez"]}} shows every entry that contains all of these words or parts of words

One look-up shows at most {most_shown} entries.

The index of the pages. "station 12 -> 7 -> 3" means that station 12 is built like station 7 and station 7 like station 3:

{index}
