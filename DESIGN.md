# VibeGenie design system

The React library interface uses a black canvas inspired by the previous Streamlit app, as requested by the user after the dashboard critique. Plain CSS and a system font stack are required, without external fonts, UI libraries, or new npm packages.

## Colour and hierarchy

The reference app's rendered `.stApp` background was inspected at https://vibegenie-music-dicovery.onrender.com/ and measured as #000000. Use that black canvas with neutral charcoal panels #111113, table headings #1c1c20, and boundaries #38383f. Primary text is #fafafa and secondary text #b3b3bd. Indigo #818cf8 identifies active navigation, links, and focus. #4f46e5 is the workspace primary control background. Amber #fbbf24 identifies pending filter edits and errors. Green #1db954 identifies the landing page's Spotify action, paired with dark text.

## Layout and components

A restrained header and three-view navigation precede a page heading and shared table. The report adds a filter panel and a divided summary strip. Panel corners are 12px, borders one pixel, body/table type 13–14px, and workspace page headings 30px. Numeric data uses tabular figures and right alignment. Active navigation retains the indigo underline, and keyboard focus has a distinct indigo outline. At narrow widths the applied report filters wrap in a compact group.

## Landing page

The landing page aligns with the workspace margins and opens with the original “Find your next obsession” headline and neural-network artwork on the black canvas. The Spotify action leads, and the demo action sits beside it on desktop and below it on mobile. The two feature descriptions use horizontal rules, and the three steps form an ordered list. The layout places the actions above the artwork on narrow screens.

The table uses sticky headings within a keyboard-focusable scroll region. Song identity stays pinned on the left and optional row actions on the right. All eleven stored audio features remain horizontally accessible, with a visible scroll cue and an expandable feature guide. Small positive values below rounding precision display as <0.01. Missing values use a dash with an accessible label. Optional row actions are supplied by a render prop. At narrow widths, filters stack, summaries wrap, and tables scroll horizontally. Active inputs have solid borders.

## Library interactions

My Library loads saved tracks and collection choices through the API. Add track, edit collection, and remove use native modal dialogs with focus containment, labelled fields, pending states, and inline errors. Collection inputs accept existing options or a new name. Successful writes reload the library and collection options. Loading, retry, empty, and success feedback belong to the library surface.

Spotify import uses an inline panel. The empty library offers import first and the catalog as a secondary action. A populated library offers sync beside Add track. The panel uses a labelled amber progress bar, announces progress and errors, and keeps the completion summary above the refreshed table. Demo sessions use the existing library empty state.

Library search matches song or artist within the loaded saved tracks. Sort choices include recently added, song A–Z, artist A–Z, and highest energy. Matching counts and a no-results recovery message accompany search.

Library Report loads collection choices, matching rows, and aggregate statistics from the API. Submitted filters live in App and survive tab switching. Draft edits apply on Run report. Reset reruns the report with empty filters. Loading, empty, validation, and retry states use the same library feedback patterns.

While editing, a Changes not applied message distinguishes draft inputs from displayed results. A separate applied-filter summary records the query behind the current result. Reversed ranges are rejected before submission while preserving the last valid results.

## Recommendations

Recommendations uses the existing workspace and tab navigation. The profile leads with library counts, listening patterns, and a mood breakdown. Mood percentages use labeled values and slim indigo bars. The options panel uses native checkboxes, a range control, and a number field. On narrow screens, insights and settings stack, and numbered results place track details above their mood and Spotify link.

Generated lists stay available across tab switches. Loading and recoverable errors appear next to the relevant action, and completed generation moves keyboard focus to the results heading. The results header links directly to the export controls. CSV download appears for either session mode. Demo sessions show a Spotify connect link in place of playlist controls.

Energy Preference is a native select in the settings row. Filtered results identify the applied preference near the track count, and a short note explains when fewer tracks match.
