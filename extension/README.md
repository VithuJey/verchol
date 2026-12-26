# Verchol for Chrome

Marks foreign and hybrid words on a Tamil page. Point at a marked word to see its label and which dictionary says so.

| Underline | Meaning |
| --- | --- |
| Red | Foreign |
| Red, double | Hybrid: a foreign and a Tamil part |
| Red, dotted | Foreign or hybrid: only the Lexicon's asterisk says so |
| Black, wavy | Contested: a loan for the Lexicon, Tamil for Sorkuvai, the Tamil Etymological Dictionary. Point at it to see each |
| Amber, dashed | Depends on the meaning: Tamil in one, foreign in another. Point at it to see each |
| Blue | From another Dravidian language |

Tamil and unclear words are not marked. An unmarked word is therefore not proven Tamil.

## Use

1. Start the engine: `verchol serve`.
2. In Chrome 128 or later, open `chrome://extensions`, turn on Developer mode, choose **Load unpacked** and pick this folder.
3. Open a Tamil page and click the Verchol button. Click again to remove the marks. The first click after starting the engine takes up to 20 seconds.

The page is read only when you click, and its words are sent only to the engine on your own computer (`127.0.0.1:8000`). Text that a page loads later is not marked until you click twice.
