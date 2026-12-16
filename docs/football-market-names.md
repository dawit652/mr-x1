# Football market names (from the site)

The site's own names for every market group (`G`) and outcome (`T`) seen in the samples:
21 pre-match matches, up to 10 live matches, and their sub-games (corners, cards,
players and others). Taken on 2026-12-15 from the site's market templates, described
under "Market and outcome names" in [1xbet-football-endpoints.md](1xbet-football-endpoints.md).

How to read a row:

- "home" and "away" stand for the site's `^1^` and `^2^`, which it replaces with the team
  names. "home win" is `W ^1^`, "1X" is `^1^ X`, "12" is `^1^ ^2^`.
- `P` stands for the numbers the site takes from the outcome's `P` (its "()"), and
  "player" for a player's name (its "[]").
- "a / b Name" is a Yes / No pair: a is "Name - Yes", b is "Name - No".
- "Seen in" says where the group appeared, and in how many of the 21 pre-match matches.

`python3 tools/football_feed.py names G ...` prints any group's templates, and
`python3 tools/football_feed.py game <id> --all` prints a match's markets with the names
filled in.

| `G` | Site name | Outcomes (`T`) | Seen in |
|---|---|---|---|
| 1 | 1x2 | 1 home; 2 X; 3 away | pre-match, 21 of 21 |
| 2 | Handicap | 7 Handicap home P; 8 Handicap away P | pre-match, 21 of 21 |
| 8 | Double Chance | 4 home Or X; 5 home Or away; 6 away Or X | pre-match, 21 of 21 |
| 9 | Draw | 178 / 215 Draw 0-0 | live |
| 11 | HT-FT | 15 HT-FT home win/home win; 16 HT-FT home win/X; 17 HT-FT home win/away win; 18 HT-FT X/home win; 19 HT-FT X/X; 20 HT-FT X/away win; 21 HT-FT away win/home win; 22 HT-FT away win/X; 23 HT-FT away win/away win; 2858 HT-FT home/away X; 2859 HT-FT away/home X; 3527 HT-FT home win/away win X (Yes); 3529 / 3530 HT-FT away win/home win X | pre-match, 20 of 21 |
| 12 | Goal Interval - Yes | 2951 home To Score From P To P Minute (Yes); 2952 away To Score From P To P Minute (Yes) | pre-match, 17 of 21 |
| 13 | Goal Interval - No | 2953 home To Score From P To P Minute (No); 2954 away To Score From P To P Minute (No) | pre-match, 17 of 21 |
| 14 | Even/Odd | 182 / 183 Total Even | pre-match, 20 of 21 |
| 15 | Total 1 | 11 Individual Total 1 Over P; 12 Individual Total 1 Under P | pre-match, 21 of 21 |
| 17 | Total | 9 Total Over P; 10 Total Under P | pre-match, 21 of 21 |
| 18 | Scores In Each Half | 188 1st Half > 2nd Half; 189 1st Half = 2nd Half; 190 1st Half < 2nd Half | pre-match, 20 of 21 |
| 19 | Both Teams To Score | 180 / 181 Both Teams To Score; 11273 / 11274 Each Team To Score P Or More | pre-match, 21 of 21 |
| 20 | Next Goal | 388 home To Score Next Goal P; 389 away To Score Next Goal P; 390 Neither Team To Score Next Goal P | pre-match, 20 of 21 |
| 27 | European Handicap | 424 European Handicap P home; 425 European Handicap P X; 426 European Handicap P away | pre-match, 20 of 21 |
| 28 | Exact Total | 1709 Total P Or More (Yes); 1737 Total From P To P (Yes) | sub-game |
| 32 | Goal In Both Halves | 478 / 479 Goals Scored In Both Halves | pre-match, 20 of 21 |
| 34 | Second Goal Time | 483 Second Match Goal - In P To P Minute; 484 Second Match Goal - In P To P Minute; 485 No Second Goal | pre-match, 20 of 21 |
| 43 | Team 1 To Win Either Half | 504 / 505 home To Win At Least One Half | pre-match, 20 of 21 |
| 44 | Team 2 To Win Either Half | 506 / 507 away To Win At Least One Half | pre-match, 20 of 21 |
| 49 | Draw In At Least One Half | 516 / 517 Draw In At Least One Half | pre-match, 20 of 21 |
| 50 | Penalty Awarded | 518 / 519 Penalty Awarded | pre-match, 8 of 21 |
| 60 | Race To | 578 Race To P Goals - home; 579 Race To P Goals - away; 580 Race To P Goals - Neither Team; 2172 Race To P Corners home; 2173 Race To P Corners away; 2174 Race To P Corners Neither Team | pre-match, 20 of 21 |
| 61 | Own Goal | 576 / 577 Own Goal | pre-match, 8 of 21 |
| 62 | Total 2 | 13 Individual Total 2 Over P; 14 Individual Total 2 Under P | pre-match, 21 of 21 |
| 71 | Half/Half | 665 Drawn 1st Half/Drawn 2nd Half; 666 Drawn 1st Half/home Win 2nd Half; 667 home Win 1st Half/away Win 2nd Half; 668 home Win 1st Half/Drawn 2nd Half; 669 home Win 1st Half/home Win 2nd Half; 670 away Win 1st Half/away Win 2nd Half; 671 away Win 1st Half/home Win 2nd Half; 672 away Win 1st Half/Drawn 2nd Half; 673 Drawn 1st Half/away Win 2nd Half | pre-match, 20 of 21 |
| 73 | Period Of First Goal | 654 First Goal To Be Scored Up To And Including 15th Minute; 655 First Goal To Be Scored In 16th Minute Or After; 656 First Goal To Be Scored Up To And Including 30th Minute; 657 First Goal To Be Scored In 31st Minute Or After; 658 First Goal To Be Scored Up To And Including Half Time; 659 First Goal To Be Scored In 46th Minute Or After; 660 First Goal To Be Scored Up To And Including 60th Minute; 661 First Goal To Be Scored In 61st Minute Or After; 662 First Goal To Be Scored Up To And Including 75th Minute; 663 First Goal To Be Scored In 76th Minute Or After; 664 No First Goal | pre-match, 17 of 21 |
| 75 | Goal In Half | 651 First Goal in 1st Half; 652 First Goal in 2nd Half; 653 No First Goal | pre-match, 14 of 21 |
| 87 | 3Way Total | 739 Total Over P (3Way); 741 Total Exactly P (3Way); 743 Total Under P (3Way) | pre-match, 21 of 21 |
| 88 | Individual 3Way Total 1 | 749 home Total (3Way) Over P; 751 Individual Total home (3Way) Exactly P; 753 home Total (3Way) Under P | pre-match, 21 of 21 |
| 89 | Individual 3Way Total 2 | 763 away Total (3Way) Over P; 764 Individual Total away (3Way) Exactly P; 765 away Total (3Way) Under P | pre-match, 21 of 21 |
| 91 | Individual Total 1 Even/Odd | 755 home Total Even; 757 home Total Odd | pre-match, 20 of 21 |
| 92 | Individual Total 2 Even/Odd | 766 away Total Even; 767 away Total Odd | pre-match, 20 of 21 |
| 96 | Goal Up To Minute | 812 / 813 Goal P Will Be Scored Up To P Minute | live |
| 99 | Asian Total | 3827 Total Over P; 3828 Total Under P | pre-match, 21 of 21 |
| 100 | To Qualify | 794 To Qualify - home; 795 To Qualify - away | live |
| 104 | How Goal Will Be Scored | 818 Goal Number P - Scored From Open Play By Kicking; 819 Goal Number P - Header; 820 Goal Number P - To Be Scored From A Direct Free Kick; 821 Goal Number P - Penalty; 822 Goal Number P - Own Goal; 2488 No Goal Number P | pre-match, 8 of 21 |
| 108 | Total Goal Minutes | 827 Total Goal Minutes P; 1802 Total Goal Minutes P Or Fewer; 1803 Total Goal Minutes P Or More | pre-match, 20 of 21 |
| 119 | Who Will Score Goal | 5869 / 5870 player To Score A Goal At Any Time | pre-match, 1 of 21 |
| 130 | Goal In Time Interval | 1720 First Goal In Time Interval From Minute P Or Later; 1781 First Goal In The Interval From P To P Minutes; 2948 No First Goal | pre-match, 20 of 21 |
| 132 | Multi Corner | 850 Multi Corner Over P; 851 Multi Corner Under P | sub-game |
| 136 | Correct Score | 731 Correct Score P; 3786 Correct Score - Any Other Score | pre-match, 20 of 21 |
| 154 | Last Goal | 475 home To Score Last Goal; 476 No One Will Score Last Goal; 477 away To Score Last Goal | pre-match, 20 of 21 |
| 156 | Penalty Awarded And Sending Off | 963 / 964 Penalty Awarded And Sending Off | pre-match, 8 of 21 |
| 158 | Substitute Player To Score | 965 / 966 Substitute Player To Score | pre-match, 6 of 21 |
| 160 | A Player Scores Two Goals (Brace) | 967 / 968 A Player To Score Two Goals | pre-match, 4 of 21 |
| 162 | A Player Scores A Hat-Trick | 969 / 970 Hat-trick | pre-match, 4 of 21 |
| 220 | To Score A Short-Handed Goal | 1041 Short-Handed Goal Will Be Scored (Yes) | pre-match, 6 of 21 |
| 275 | Any Team To Win By | 4850 / 4851 Any Team To Win With Difference Of P Goal(s); 4918 / 4919 Any Team To Win With Difference Of P Or More Goals | pre-match, 20 of 21 |
| 279 | First Corner In X To Y Minute | 1129 First Corner From P To P Minute (Yes) | sub-game |
| 281 | Draw And Total Corners Under/Over | 1131 / 1132 Draw And Total Corners Under P; 1133 / 1134 Draw And Total Corners Over P | pre-match, 10 of 21 |
| 283 | Team To Win And Total Corners Under/Over | 1135 / 1136 home Wins And Total Corners Under P; 1137 / 1138 home Wins And Total Corners Over P; 1139 / 1140 away Wins And Total Corners Under P; 1141 / 1142 away Wins And Total Corners Over P | pre-match, 10 of 21 |
| 285 | Total Each Team To Score Under/Over | 1143 / 1144 Each Team Will Score Under P; 1145 / 1146 Each Team Will Score Over P | pre-match, 20 of 21 |
| 303 | Result In Minute | 1189 home To Win In P Minute; 1190 Draw In P Minute; 1191 away To Win In P Minute | pre-match, 18 of 21 |
| 305 | Win Or Draw In Minute | 1192 1X In P Minute; 1193 12 In P Minute; 1194 X2 In P Minute | pre-match, 17 of 21 |
| 307 | Handicap In Minute | 1195 Handicap home P In P Minute; 1196 Handicap away P In P Minute | pre-match, 1 of 21 |
| 309 | Total In Minute | 1197 Total Over P In P Minute; 1198 Total Under P In P Minute | pre-match, 20 of 21 |
| 317 | Corners To Be Taken From All Four Corners Of The Field | 1206 / 1207 Corners To Be Taken From All Four Corners Of The Pitch | sub-game |
| 367 | Highest Scoring Match Total | 1323 Highest Scoring Match Total Over P; 1324 Highest Scoring Match Total Under P | pre-match, 1 of 21 |
| 369 | Highest Scoring Team Total | 1325 Highest Scoring Team Total Over P; 1326 Highest Scoring Team Total Under P | pre-match, 1 of 21 |
| 763 | Both Teams To Score In Minute | 1503 / 1504 Both Teams To Score Before And Including P Minute | pre-match, 20 of 21 |
| 800 | Injury Time Goal | 1552 / 1553 Injury Time Goal In At Least One Half; 2789 / 2790 Injury Time Goal In Second Half | pre-match, 18 of 21 |
| 829 | HT-FT + Total | 1652 / 1653 home/home And Total Over P; 1668 / 1669 away/away And Total Over P | pre-match, 20 of 21 |
| 830 | Next Corner | 1688 Next Corner P home; 1689 Next Corner P away; 1690 Next Corner P No Corner; 1691 Last Corner home; 1692 Last Corner away | live |
| 852 | Win To Nil | 1808 / 1809 Any Team To Win To Nil | pre-match, 20 of 21 |
| 854 | Both Teams To Score + Total | 1812 / 1813 Both Teams To Score + Total Under P; 1814 / 1815 Both Teams To Score + Total Over P | live |
| 858 | At Least One Team Will Not Score + Total | 1820 / 1821 At Least One Team Will Not Score + Total Under P; 1822 / 1823 At Least One Team Will Not Score + Total Over P | pre-match, 20 of 21 |
| 860 | Both Teams To Score In Both Halves | 1824 / 1825 Both Teams To Score In Both Halves | pre-match, 20 of 21 |
| 864 | Win By | 1828 / 1829 home To Win By P Goals; 1830 / 1831 home To Win By P - P Goals; 1834 / 1835 away To Win By P Goals; 1836 / 1837 away To Win By P - P Goals; 2450 Draw; 2832 home To Win By P Goals; 2833 away To Win By P Goals; 2834 home To Win By P Goals Or More; 2835 away To Win By P Goals Or More | pre-match, 21 of 21 |
| 881 | First To Happen | 1023 First To Happen - Goal Before Substitution; 1024 First To Happen - Substitution Before Goal; 3556 Goal Before Corner; 3557 First To Happen - Corner Before Goal; 10465 From P:00 To P:59 - First To Happen - Throw In; 10466 From P:00 To P:59 - First To Happen - Corner; 10467 From P:00 To P:59 - First To Happen - Free Kick; 10468 From P:00 To P:59 - First To Happen - Penalty; 10469 From P:00 To P:59 - First To Happen - Goal Kick; 10470 From P:00 To P:59 - None Will Happen | sub-game |
| 883 | Fouls | 4460 / 4461 Will There Be An Unconverted Penalty In The Match; 6000 Both Teams To Get Red Cards | pre-match, 8 of 21 |
| 887 | Goal In Time Interval - Yes/No | 2949 / 2950 Goal From P To P Minute | pre-match, 20 of 21 |
| 901 | Total Goals By Halves | 512 / 513 Both Halves Over P Goals; 514 / 515 Both Halves Under P Goals | pre-match, 20 of 21 |
| 914 | Last Corner In X To Y Minute | 1889 Last Corner From P To P Minute (Yes) | sub-game |
| 1032 | Method Of Qualifying | 1098 / 1099 Penalty Shootout; 2577 / 2578 A Team Will Qualify In Regular Time; 2579 / 2580 A Team Will Qualify In Extra Time | live |
| 1091 | Total Matches With TO/TU | 2200 Total Matches With Total Over P: Over P; 2201 Total Matches With Total Over P: Under P; 2202 Total Matches With Total Under P: Over P; 2203 Total Matches With Total Under P: Under P | pre-match, 1 of 21 |
| 2382 | First 5 Minutes | 2741 / 2742 Goal In First 5 Minutes; 2743 / 2744 Corner In First 5 Minutes; 2745 / 2746 Y/R Card In First 5 Minutes; 2747 / 2748 Penalty In First 5 Minutes | sub-game |
| 2412 | Team 1 First Goal In Interval | 2791 home First Goal Up To P Minute; 2792 home First Goal In P Minute Or Later | pre-match, 19 of 21 |
| 2414 | Team 2 First Goal In Interval | 2793 away First Goal Up To P Minute; 2794 away First Goal In P Minute Or Later | pre-match, 19 of 21 |
| 2416 | Team And Goal Time | 2795 home To Score First And First Goal Up To P Minute; 2796 home To Score First And First Goal After P Minute; 2797 away To Score First And First Goal Up To P Minute; 2798 away To Score First And First Goal After P Minute; 2799 No First Goal | pre-match, 17 of 21 |
| 2418 | To Keep Clean Sheet | 2803 home To Keep Clean Sheet; 2804 away To Keep Clean Sheet | pre-match, 17 of 21 |
| 2422 | Team 1 Scores In Halves | 2808 home - 1st Half > 2nd Half; 2809 home - 1st Half = 2nd Half; 2810 home - 1st Half < 2nd Half | pre-match, 20 of 21 |
| 2424 | Team 2 Scores In Halves | 2811 away - 1st Half > 2nd Half; 2812 away - 1st Half = 2nd Half; 2813 away - 1st Half < 2nd Half | pre-match, 20 of 21 |
| 2428 | Team 1, Corner From Minute To Minute | 2815 / 2816 home, Corner In The Interval P Minutes | sub-game |
| 2430 | Team 2, Corner From Minute To Minute | 2817 / 2818 away, Corner In The Interval P Minutes | sub-game |
| 2440 | Team Goals | 2828 Only home To Score; 2829 Only away To Score; 2831 No Goals | pre-match, 19 of 21 |
| 2444 | Total And Both To Score | 3523 / 3524 Both Teams To Score + Total Over P; 3525 / 3526 Both Teams To Score + Total Under P | pre-match, 20 of 21 |
| 2452 | Team 1, First Goal In Half | 2850 First Goal Of home In P Half; 2851 home Not To Score | pre-match, 3 of 21 |
| 2454 | Team 2, First Goal In Half | 2852 First Goal Of away In P Half; 2853 away Not To Score | pre-match, 3 of 21 |
| 2456 | Team 1, First Goal In Interval | 2854 First Goal Of home From P To P Minute; 2855 home Not To Score | pre-match, 17 of 21 |
| 2458 | Team 2, First Goal In Interval | 2856 First Goal Of away From P To P Minute; 2857 away Not To Score | pre-match, 17 of 21 |
| 2460 | Corner From Minute To Minute | 2860 / 2861 Corner In The Interval P Minutes | sub-game |
| 2468 | Team 1, First Player To Score | 2870 home, First To Score - player; 3034 home Not To Score | sub-game |
| 2470 | Team 2, First Player To Score | 2871 away, First To Score - player; 3035 away Not To Score | sub-game |
| 2474 | Team To Be Losing During The Match + Result | 5209 / 5210 home To Come From Behind And home To Win Or X In The Match; 5211 / 5212 away To Come From Behind And away To WIn Or X In The Match | pre-match, 17 of 21 |
| 2659 | Goalkeeper To Score | 4464 Goalkeeper Will Score (Yes) | pre-match, 3 of 21 |
| 2663 | 1, Result + Total | 196 / 206 home To Win And Total < P; 197 / 207 home To Win And Total > P; 198 / 208 home Not To Lose And Total < P; 199 / 209 home Not To Lose And Total > P | pre-match, 20 of 21 |
| 2665 | 2, Result + Total | 191 / 211 away To Win And Total < P; 192 / 212 away To Win And Total > P; 193 / 213 away Not To Lose And Total < P; 194 / 214 away Not To Lose And Total > P | pre-match, 20 of 21 |
| 2667 | Draw + Total | 201 / 202 Draw And Total < P; 203 / 204 Draw And Total > P | pre-match, 20 of 21 |
| 2668 | Double Chance + Total | 1558 home win or away win + Total Under P (Yes); 1559 home win or away win + Total Over P (Yes); 1635 home or away + Total Under P (No); 1636 home or away + Total Over P (No) | live |
| 2724 | Highest Scoring Home Team Total | 3533 Highest Scoring Home Team Total Over P; 3534 Highest Scoring Home Team Total Under P | pre-match, 1 of 21 |
| 2726 | Highest Scoring Away Team Total | 3535 Highest Scoring Away Team Total Over P; 3536 Highest Scoring Away Team Total Under P | pre-match, 1 of 21 |
| 2740 | Goal After Corner | 3572 / 3573 A Goal Within P Seconds After Corner | pre-match, 6 of 21 |
| 2750 | Remaining Time Outcome | 3626 home win After Score P; 3627 X After Score P; 3628 away win After Score P | live |
| 2839 | Total In The Interval (5m) | 3808 Total Over P In The Interval From P:00 To P:59 Minute; 3809 Total Under P In The Interval From P:00 To P:59 Minute | live |
| 2851 | Both Teams To Score Yes/No + Total | 2837 Both Teams To Score - Yes + Total Over P; 2838 Both Teams To Score - No + Total Over P; 2839 Both Teams To Score - Yes + Total Under P; 2840 Both Teams To Score - No + Total Under P | pre-match, 20 of 21 |
| 2854 | Asian Handicap | 3829 Handicap home P; 3830 Handicap away P | pre-match, 21 of 21 |
| 2866 | Team 1 Win To Nil | 200 / 205 home To Win To Nil | pre-match, 20 of 21 |
| 2867 | Team 2 Win To Nil | 195 / 210 away To Win To Nil | pre-match, 20 of 21 |
| 2876 | Team 1 To Score N Goals | 1747 / 1748 home Will Score P - P Goals | pre-match, 20 of 21 |
| 2878 | Team 2 To Score N Goals | 1749 / 1750 away Will Score P - P Goals | pre-match, 20 of 21 |
| 2880 | Team 1 To Score Goals In A Row | 1125 / 1126 home To Score P Or More Goals In A Row | pre-match, 20 of 21 |
| 2882 | Team 2 To Score Goals In A Row | 1127 / 1128 away To Score P Or More Goals In A Row | pre-match, 20 of 21 |
| 2884 | Team 1 To Score Goal N From Minute To Minute | 814 / 815 home To Score Its Goal P Up To P Minute | pre-match, 17 of 21 |
| 2886 | Team 2 To Score Goal N From Minute To Minute | 816 / 817 away To Score Its Goal P Up To P Minute | pre-match, 17 of 21 |
| 2888 | Team 1 To Score Their Goal In Which Half | 4406 home To Score Its P Goal In P Half; 4408 home Not To Score Its P Goal | pre-match, 20 of 21 |
| 2890 | Team 2 To Score Their Goal In Which Half | 4407 away To Score Its P Goal In P Half; 4409 away Not To Score Its P Goal | pre-match, 20 of 21 |
| 2987 | W1 + Total 1 | 3973 / 3974 home win And Team Total home Over P; 10334 / 10335 home To Win And Individual Total Under P | pre-match, 20 of 21 |
| 2989 | W2 + Total 2 | 3975 / 3976 away win And Team Total away Over P; 10336 / 10337 away To Win And Individual Total Under P | pre-match, 20 of 21 |
| 3005 | Outcome + Number Of Goals | 3984 home And Number Of Goals P (Yes); 3988 away And Number Of Goals P (Yes) | pre-match, 20 of 21 |
| 3007 | Outcome Of The First Half Or The Match | 3990 / 3991 home win In The First Half Or In The Match; 3992 / 3993 X In The First Half Or In The Match; 3994 / 3995 away win In The First Half Or In The Match | pre-match, 20 of 21 |
| 3009 | Match Result + First Half Total | 3996 / 3997 home win And Total Of The First Half Over P; 4000 / 4001 away win And Total Of The First Half Over P | pre-match, 20 of 21 |
| 3011 | Total By Halves | 4002 / 4003 First Half Total Over P And Second Half Total Over P | pre-match, 20 of 21 |
| 3239 | Both Halves To Be Won By Different Teams | 4466 / 4467 Both Halves To Be Won By Different Teams | pre-match, 20 of 21 |
| 3265 | Correct Score - Group Bet | 7197 Correct Score P Or P Or P (Yes) | pre-match, 20 of 21 |
| 3309 | Individual Total 1 Exact Number Of Goals | 4554 Individual Total home P And Less; 4555 Individual Total home P; 4556 Team 1 Total - P Or More Goals | pre-match, 20 of 21 |
| 3311 | Individual Total 2 Exact Number Of Goals | 4563 Individual Total 2 P; 4564 Team 2 Total - P Or More Goals | pre-match, 20 of 21 |
| 3493 | Goals In A Row By A Single Team | 4852 / 4853 P Or More Goals In A Row Scored By A Single Team | pre-match, 20 of 21 |
| 3505 | Goalkeeper To Be Sent Off | 4880 Goalkeeper To Be Sent Off (Yes) | pre-match, 8 of 21 |
| 3559 | Next Goal, Handicap | 4962 Next Goal P, Handicap home P; 4963 Next Goal P, Handicap away P | live |
| 3561 | Next Goal, Double Chance | 4964 home Or Neither To Score Next Goal P; 4965 home Or away To Score Next Goal P; 4966 away Or Neither To Score Next Goal P | live |
| 6681 | To Score In Both Halves | 5194 home To Score In Both Halves; 5195 away To Score In Both Halves | pre-match, 12 of 21 |
| 7225 | Team 1, Multi Corner | 5974 home, Multi Corner Over P; 5975 home, Multi Corner Under P | sub-game |
| 7227 | Team 2, Multi Corner | 5976 away, Multi Corner Over P; 5977 away, Multi Corner Under P | sub-game |
| 7733 | Handicap 1 + Total | 6644 Handicap home P + TO P; 6645 Handicap home P + TU P | live |
| 7735 | Handicap 2 + Total | 6646 Handicap away P + TO P; 6647 Handicap away P + TU P | live |
| 7807 | Next Corner (2Way) | 6756 Next Corner P - home (2Way); 6757 Next Corner P - away (2Way) | sub-game |
| 7875 | To Score First Goal And Win | 6844 / 6845 home To Score First Goal And Win; 6846 / 6847 away To Score First Goal And Win | pre-match, 20 of 21 |
| 7877 | To Score First Goal And Not Win | 6848 / 6849 home To Score First Goal And Not Win; 6850 / 6851 away To Score First Goal And Not Win | pre-match, 20 of 21 |
| 7879 | To Score First Goal And Draw | 6852 / 6853 home To Score First Goal And Draw; 6854 / 6855 away To Score First Goal And Draw | pre-match, 18 of 21 |
| 7881 | To Score First Goal And Lose | 6856 / 6857 home To Score First Goal And Lose Match; 6858 / 6859 away To Score First Goal And Lose Match | pre-match, 20 of 21 |
| 7961 | Multi Goal | 6947 Multi Goal P | pre-match, 1 of 21 |
| 8015 | First Goal Time | 480 First Match Goal From P To P Minute; 481 First Match Goal From P To P Minute; 482 No First Goal | pre-match, 20 of 21 |
| 8029 | Team 1, Player To Score Last Goal | 7073 home, player - To Score Last Goal; 15617 home Not To Score | sub-game |
| 8031 | Team 2, Player To Score Last Goal | 7074 away, player - To Score Last Goal; 15618 away Not To Score | sub-game |
| 8097 | Score During The Match | 7171 Score P Or P During The Match (Yes) | pre-match, 20 of 21 |
| 8201 | Headed Goal | 3560 / 3561 Headed Goal | pre-match, 8 of 21 |
| 8213 | Goal From Outside The Penalty Area | 7428 / 7429 A Goal To Be Scored From Outside The Penalty Area | pre-match, 5 of 21 |
| 8427 | Asian Team Total 1 | 7778 Team 1 Total Over P; 7779 Team 1 Total Under P | pre-match, 21 of 21 |
| 8429 | Asian Team Total 2 | 7780 Team 2 Total Over P; 7781 Team 2 Total Under P | pre-match, 21 of 21 |
| 8801 | Team 1, Multi Goal | 8535 home, Multi Goal P | pre-match, 1 of 21 |
| 8803 | Team 2, Multi Goal | 8536 away, Multi Goal P | pre-match, 1 of 21 |
| 8863 | Correct Score (17Way) | 8617 Correct Score P (17Way); 8618 Correct Score After P - Any Other (17Way) | pre-match, 20 of 21 |
| 8931 | At Least One Team Will Score | 8788 / 8789 At Least One Team Will Score Over P | pre-match, 20 of 21 |
| 9107 | Score During The Match | 9250 / 9251 Score P During The Match | pre-match, 20 of 21 |
| 9151 | Team 1 Total In Minute | 9436 Individual Total home Over P In P Minute; 9437 Individual Total home Under P In P Minute | pre-match, 20 of 21 |
| 9152 | Team 2 Total In Minute | 9438 Individual Total away Over P In P Minute; 9439 Individual Total away Under P In P Minute | pre-match, 20 of 21 |
| 9240 | How Many Teams Will Score Specified Number Of Goals | 9724 Teams To Score P Goals - TO P; 9725 Teams To Score P Goals - TU P | pre-match, 1 of 21 |
| 9242 | Event | 1893 player (Yes) | sub-game |
| 9313 | Team 1 To Score Specified Goal + Outcome | 9918 / 9919 home To Score P Goal(s) + home win; 9920 / 9921 home To Score P Goal(s) + X; 9922 / 9923 home To Score P Goal(s) + away win | pre-match, 19 of 21 |
| 9314 | Team 2 To Score Specified Goal + Outcome | 9924 / 9925 away To Score P Goal(s) + home win; 9926 / 9927 away To Score P Goal(s) + X; 9928 / 9929 away To Score P Goal(s) + away win | pre-match, 19 of 21 |
| 9315 | Team 1 To Score Specified Goal + Double Chance | 9930 / 9931 home To Score P Goal(s) + 1X; 9932 / 9933 home To Score P Goal(s) + 12; 9934 / 9935 home To Score P Goal(s) + X2 | pre-match, 20 of 21 |
| 9316 | Team 2 To Score Specified Goal + Double Chance | 9936 / 9937 away To Score P Goal(s) + 1X; 9938 / 9939 away To Score P Goal(s) + 12; 9940 / 9941 away To Score P Goal(s) + X2 | pre-match, 20 of 21 |
| 9322 | Both Teams To Score + Double Chance | 9954 / 9955 At Least One Team Not To Score And 1X; 9956 / 9957 At Least One Team Not To Score And 2X | pre-match, 19 of 21 |
| 9346 | Each Team, Total In Time Interval | 13546 / 13547 Each Team Total Over P From P:00 To P:59 | pre-match, 17 of 21 |
| 9348 | Total Goal Minutes | 10010 Total Goal Minutes Over P; 10011 Total Goal Minutes Under P | pre-match, 20 of 21 |
| 9380 | Team 1, Intermediate Total | 13538 home Over P From P:00 To P:59 Minute; 13539 home Under P From P:00 To P:59 Minute | pre-match, 17 of 21 |
| 9381 | Team 2, Intermediate Total | 13542 away Over P From P:00 To P:59 Minute; 13543 away Under P From P:00 To P:59 Minute | pre-match, 17 of 21 |
| 9394 | Leader After Corners | 10160 Leader After P Corners - home win; 10161 Leader After P Corners - X; 10163 Leader After P Corners - away win; 13642 No Corner P | live |
| 9399 | Corner Up To Minute | 10176 Corner Number P Up To P Min (No) | sub-game |
| 9404 | To Score In Both Halves | 10209 / 10210 Only home To Score In Both Halves; 10211 / 10212 Only away To Score In Both Halves; 10213 / 10214 Only One Team To Score In Both Halves | pre-match, 20 of 21 |
| 9405 | Last To Happen | 10197 Last To Happen - Throw-in; 10198 Last To Happen - Foul; 10199 Last To Happen - Goal Kick; 10200 Last To Happen - Offside; 10201 Last To Happen - Corner; 10202 Last To Happen - Goal | sub-game |
| 9406 | Score After Two Goals | 10217 2:0 After Two Scored Goals; 10218 1:1 After Two Scored Goals; 10219 0:2 After Two Scored Goals; 10220 Two Goals Will Not Be Scored | pre-match, 17 of 21 |
| 9407 | Score After Three Goals | 10221 3:0 After Three Scored Goals; 10222 2:1 After Three Scored Goals; 10223 1:2 After Three Scored Goals; 10224 0:3 After Three Scored Goals; 10225 Three Goals Will Not Be Scored | pre-match, 17 of 21 |
| 9408 | Score After Four Goals | 10226 4:0 After Four Scored Goals; 10227 3:1 After Four Scored Goals; 10228 2:2 After Four Scored Goals; 10229 1:3 After Four Scored Goals; 10230 0:4 After Four Scored Goals; 10231 Four Goals Will Not Be Scored | pre-match, 17 of 21 |
| 9418 | Match Result And Team Stats | 10284 / 10285 home To Win And To Take Over P Corners; 10286 / 10287 home To Win And To Take Under P Corners; 10288 / 10289 home To Win And Total Yellow Cards In The Match Over P; 10290 / 10291 home To Win And Total Yellow Cards In The Match Under P; 10292 / 10293 home To Win And Opposing Team To Get Over P Yellow Cards; 10294 / 10295 home To Win And Opposing Team To Get Under P Yellow Cards; 10296 / 10297 away To Win And To Take Over P Corners; 10298 / 10299 away To Win And To Take Under P Corners; 10300 away To Win And Total Yellow Cards In The Match Over P (Yes); 10302 / 10303 away To Win And Total Yellow Cards In The Match Under P; 10304 away To Win And Opposing Team To Get Over P Yellow Cards (Yes); 10306 away To Win And Opposing Team To Get Under P Yellow Cards (Yes) | pre-match, 10 of 21 |
| 9422 | Team 1, Total Penalties | 10324 home Total Penalties Over P; 10325 home Total Penalties Under P | pre-match, 8 of 21 |
| 9423 | Ball Will Enter The Net But A Goal Will Not Be Awarded | 10328 / 10329 Ball Will Enter The Net But A Goal Will Not Be Awarded | pre-match, 3 of 21 |
| 9427 | Match Result And Total Yellow Cards | 10354 X And Total Yellow Cards Over P (Yes); 10356 / 10357 X And Total Yellow Cards Under P | pre-match, 1 of 21 |
| 9429 | Double Chance + Team 2 Total | 10342 / 10343 away Not To Lose And Individual Total Over P; 10344 away Not To Lose And Individual Total Over P (No); 10345 away Not To Lose And Individual Total Under P (No); 10370 / 10371 1X And away Total Over P; 10386 / 10387 12 And away Total Over P | pre-match, 19 of 21 |
| 9430 | Draw + Team 1 Total | 10346 / 10347 X And home Over P | pre-match, 19 of 21 |
| 9431 | Draw + Team 2 Total | 10350 / 10351 X And away Over P | pre-match, 19 of 21 |
| 9432 | W1 + Team 2 Total | 10358 / 10359 home win And away Total Over P | pre-match, 19 of 21 |
| 9433 | W2 + Team 1 Total | 10362 / 10363 away win And home Total Over P | pre-match, 19 of 21 |
| 9440 | Goal In Numerical Advantage | 10404 / 10405 Goal In Numerical Advantage | pre-match, 6 of 21 |
| 9555 | Team 1 To Be Losing By Specified Number Of Goals During The Match And To Win The Match | 10320 / 10321 home To Be Losing By P Goals During The Match And To Win The Match | pre-match, 2 of 21 |
| 9886 | Both Teams To Get Cards | 11990 / 11991 Both Teams To Get Cards; 12006 / 12007 Both Teams To Get P Or More Cards Each | sub-game |
| 9894 | Goals From The Penalty Area | 12024 Goals From The Penalty Area Over P; 12025 Goals From The Penalty Area Under P | pre-match, 3 of 21 |
| 9897 | Both Teams To Score In At Least One Half | 12031 / 12032 Both Teams To Score In At Least One Half | pre-match, 20 of 21 |
| 9898 | Win Or Correct Score | 12033 home Or P (Yes); 12035 away Or P (Yes); 12037 home Or P Or P (Yes); 12039 away Or P Or P (Yes) | pre-match, 20 of 21 |
| 9913 | Match Result Or Total | 12068 home Or Total Over P; 12069 home Or Total Under P; 12070 away Or Total Over P; 12071 away Or Total Under P | live |
| 9914 | Match Result Or Both To Score | 12074 home Or Both To Score; 12075 home Or Both Not To Score; 12076 away Or Both To Score; 12077 away Or Both Not To Score; 12078 X Or Both To Score; 12079 X Or Both Not To Score | live |
| 9929 | Team 1, All Goals To Be Scored In One Side Of The Field | 12143 / 12144 home, All Goals To Be Scored On One Side Of The Field | pre-match, 17 of 21 |
| 9930 | Team 2, All Goals To Be Scored In One Side Of The Field | 12145 / 12146 away, All Goals To Be Scored On One Side Of The Field | pre-match, 17 of 21 |
| 9934 | Team 1 - Total Goal Minutes | 12158 home - Total Goal Minutes Over P; 12159 home - Total Goal Minutes Under P | pre-match, 17 of 21 |
| 9935 | Team 2 - Total Goal Minutes | 12160 away - Total Goal Minutes Over P; 12161 away - Total Goal Minutes Under P | pre-match, 17 of 21 |
| 9939 | Exact Number | 4546 / 4547 Total P Or Less; 4548 / 4549 Total P; 4550 / 4551 Total From P To P; 4552 / 4553 Total P Or More | pre-match, 21 of 21 |
| 9972 | All Goals To Be Scored In One Side Of The Field | 12580 / 12581 All Goals To Be Scored In One Side Of The Field | pre-match, 17 of 21 |
| 10032 | To Come From Behind And Win - Team 1 | 496 / 497 home To Come From Behind And Win | pre-match, 20 of 21 |
| 10033 | To Come From Behind And Win - Team 2 | 498 / 499 away To Come From Behind And Win | pre-match, 20 of 21 |
| 10034 | Any Team To Come From Behind And Win | 1810 / 1811 Any Team To Come From Behind And Win | pre-match, 20 of 21 |
| 10035 | Last Goal Time | 837 Last Goal From P To P Minute (Yes); 962 No Last Goal | pre-match, 20 of 21 |
| 10037 | Team 1 To Score A Goal In Both Halves | 486 / 487 home To Score A Goal In Both Halves | pre-match, 20 of 21 |
| 10038 | Team 2 To Score A Goal In Both Halves | 488 / 489 away To Score A Goal In Both Halves | pre-match, 20 of 21 |
| 10039 | Team 1 To Win By Exactly One Goal Or To Draw | 500 / 501 home To Win By Exactly One Goal Or To Draw | pre-match, 20 of 21 |
| 10040 | Team 2 To Win By Exactly One Goal Or To Draw | 502 / 503 away To Win By Exactly One Goal Or To Draw | pre-match, 20 of 21 |
| 10041 | Team 1 Time In The Lead (min) | 1029 home To Lead Over P Min; 1030 home To Lead Under P Min | pre-match, 17 of 21 |
| 10042 | Team 2 Time In The Lead (min) | 1031 away To Lead Over P Min; 1032 away To Lead Under P Min | pre-match, 17 of 21 |
| 10043 | Draw Duration (min) | 1033 Draw For Over P Minutes; 1034 Draw For Under P Minutes | pre-match, 20 of 21 |
| 10044 | Team 1, Qualification Method | 1090 home To Qualify In Extra Time (Yes); 1094 home To Qualify Through Penalty Shootout (Yes); 2094 home To Qualify In 90 Mins (Including Injury Time) (Yes) | live |
| 10045 | Team 2, Qualification Method | 1092 away To Qualify In Extra Time (Yes); 1096 away To Qualify Through Penalty Shootout (Yes); 2096 away To Qualify In 90 Mins (Including Injury Time) (Yes) | live |
| 10046 | Team 1 To Win Both Halves | 508 / 509 home To Win Both Halves | pre-match, 20 of 21 |
| 10047 | Team 2 To Win Both Halves | 510 / 511 away To Win Both Halves | pre-match, 20 of 21 |
| 10048 | Draw In Both Halves | 2353 / 2354 Draw in Both Halves | pre-match, 20 of 21 |
| 10049 | Team 1 To Score Their First Goal In Time Interval | 2557 / 2558 home To Score Its First Goal From P To P Minute | pre-match, 17 of 21 |
| 10050 | Team 2 To Score Their First Goal In Time Interval | 2559 / 2560 away To Score Its First Goal From P To P Minute | pre-match, 17 of 21 |
| 10051 | Team 1 To Score Their Last Goal In Time Interval | 2561 / 2562 home To Score Its Last Goal From P To P Minute | pre-match, 17 of 21 |
| 10052 | Team 2 To Score Their Last Goal In Time Interval | 2563 / 2564 away To Score Its Last Goal From P To P Minute | pre-match, 17 of 21 |
| 10060 | Team 1 To Lead In The Match And Not To Lose The Match | 4854 / 4855 home To Lead In The Score And Will Not Lose The Match | pre-match, 20 of 21 |
| 10061 | Team 2 To Lead In The Match And Not To Lose The Match | 4856 / 4857 away To Lead In The Score And Will Not Lose The Match | pre-match, 20 of 21 |
| 10062 | Team 1 Player To Get Red Card | 1082 / 1083 home Player To Get Red Card | pre-match, 6 of 21 |
| 10063 | Team 2 Player To Get Red Card | 1084 / 1085 away Player To Get Red Card | pre-match, 6 of 21 |
| 10082 | Goal Scored By Kicking | 3558 / 3559 Goal Scored By Kicking | pre-match, 8 of 21 |
| 10083 | Goal Directly From Free Kick | 3562 / 3563 Goal Directly From A Free Kick | pre-match, 8 of 21 |
| 10084 | Team 2, Total Penalties | 10326 away Total Penalties Over P; 10327 away Total Penalties Under P | pre-match, 8 of 21 |
| 10085 | Team 1 To Be Losing By A Specified Number Of Goals During The Match And Not To Lose The Match | 10268 / 10269 home To Be Losing By P Goals During The Match And Not To Lose The Match | pre-match, 17 of 21 |
| 10086 | Team 2 To Be Losing By A Specified Number Of Goals During The Match And Not To Lose The Match | 10276 / 10277 away To Be Losing By 2 Goals During The Match And Not To Lose The Match | pre-match, 17 of 21 |
| 10091 | Team 1 To Win The 1st Half And Not To Win The Match | 10274 / 10275 home To Win 1st Half And Not Win The Match | pre-match, 17 of 21 |
| 10092 | Team 2 To Win The 1st Half And Not To Win The Match | 10282 / 10283 away To Win 1st Half And Not Win The Match | pre-match, 17 of 21 |
| 10094 | Any Team To Be Losing By N Goals During The Match And To Win The Match | 12584 / 12585 Either Team To Be Trailing By P Goals During The Match And Win | pre-match, 14 of 21 |
| 10095 | Any Team To Be Losing By N Goals During The Match And Not To Lose The Match | 12586 / 12587 Either Team To Be Trailing By P Goals During The Match And Not To Lose | pre-match, 20 of 21 |
| 10096 | Neither To Score In Both Halves | 10215 / 10216 Neither Team To Score In Both Halves | pre-match, 20 of 21 |
| 10098 | Penalty And No Sending Off In Match | 10390 / 10391 Penalty Awarded And No Sending Off | pre-match, 8 of 21 |
| 10099 | No Penalty And A Sending Off In Match | 10392 / 10393 Sending Off And No Penalty Awarded | pre-match, 8 of 21 |
| 10100 | No Penalty And No Sending Off In Match | 10394 / 10395 No Penalty Awarded And No Sending Off | pre-match, 8 of 21 |
| 10101 | Penalty Or Sending Off In Match | 10396 / 10397 Penalty Awarded Or Sending Off | pre-match, 8 of 21 |
| 10103 | Sending Off | 520 / 521 Sending Off | pre-match, 8 of 21 |
| 10106 | 1X + Team 1 Total | 10338 / 10339 home Not To Lose And Individual Total Over P; 10340 / 10341 home Not To Lose And Individual Total Under P | pre-match, 19 of 21 |
| 10107 | 2X + Team 1 Total | 10366 / 10367 X2 And home Total Over P | pre-match, 19 of 21 |
| 10108 | 12 + Team 1 Total | 10382 / 10383 12 And home Total Over P | pre-match, 19 of 21 |
| 10161 | Score Draw | 179 / 216 Score Draw | pre-match, 20 of 21 |
| 10190 | Result After A Specific Number Of Goals | 13061 home To Win After P Goals; 13062 Draw After P Goals; 13063 away To Win After P Goals | live |
| 10204 | Time Periods With No Goals (By Team) | 13109 / 13110 home, Maximum Time Period With No Goals Under P Minutes; 13113 / 13114 away, Maximum Time Period With No Goals Under P Minutes | pre-match, 17 of 21 |
| 10262 | Team To Take First Penalty | 13250 First Penalty To Be Taken By home; 13251 First Penalty To Be Taken By away; 13252 No Penalty | pre-match, 6 of 21 |
| 10577 | Either Team To Be Losing During The Match And To Avoid Defeat | 14173 / 14174 Either Team To Be Losing During The Match And Avoid Defeat | pre-match, 17 of 21 |
| 11142 | Player To Score A Goal Including Substitutions | 15619 player To Score A Goal Including Substitutions (Yes) | sub-game |
| 11212 | 1X2 + Each Team To Score | 15770 / 15773 home win And Both Teams To Score; 15771 / 15774 away win And Both Teams To Score; 15772 / 15775 X And Both Teams To Score; 15776 / 15779 home + Each Team To Score P Or More; 15777 / 15780 away + Each Team To Score P Or More; 15778 / 15781 X + Each Team To Score P Or More | pre-match, 20 of 21 |
| 11396 | Team 1 To Score Their First Goal In Half | 1147 / 1148 home To Score Its First Goal in P Half | pre-match, 17 of 21 |
| 11397 | Team 2 To Score Their First Goal In Half | 1149 / 1150 away To Score Its First Goal in P Half | pre-match, 17 of 21 |
| 11412 | Double Chance + Both Teams To Score | 16258 / 16261 12 And Both Teams To Score; 16259 / 16262 1X And Both Teams To Score; 16260 / 16263 X2 And Both Teams To Score; 16264 / 16267 homeaway + Each Team To Score P Or More; 16265 / 16268 home^X^ + Each Team To Score P Or More; 16266 / 16269 away^X^ + Each Team To Score P Or More | pre-match, 20 of 21 |
| 11566 | Player To Score First Goal Including Substitutions | 16646 player To Score First Goal Including Substitutions (Yes) | sub-game |
| 11567 | Player To Score Last Goal Including Substitutions | 16648 player To Score Last Goal Including Substitutions (Yes) | sub-game |
| 11568 | Total Goals Scored By Player Including Substitutions | 16650 player To Score Including Substitutions Over P | sub-game |
| 11570 | Player To Score A Header Including Substitutions | 16656 player To Score A Header Including Substitutions (Yes) | sub-game |
| 11571 | Player To Score From Outside The Penalty Area Including Substitutions | 16658 player To Score From Outside The Penalty Area Including Substitutions (Yes) | sub-game |
| 11581 | 1X2 (2UP) | 16684 W1 (2UP); 16685 X; 16686 W2 (2UP) | pre-match, 20 of 21 |
| 11607 | Team 1. First Penalty | 16772 home's First Penalty Will Be Awarded And Scored; 16773 home's First Penalty Will Be Awarded And Not Scored | pre-match, 6 of 21 |
| 11608 | Team 2. First Penalty | 16774 away's First Penalty Will Be Awarded And Scored; 16775 away's First Penalty Will Be Awarded And Not Scored | pre-match, 6 of 21 |
| 11619 | Each Team To Lead | 16797 / 16798 Each Team To Lead | pre-match, 20 of 21 |
