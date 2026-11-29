I wanted to know whether giving Claude a line-fitting tool changed how it estimated acceleration from a table of measurements. I compared runs where the tool was unavailable, optional or required. I measured both the accuracy of the final answer and whether Claude asked for the tool.

Every answer in the first development stage passed the numerical grader. When I checked the CLI usage records, I found that a server-side advisor had run in 31 of 48 distinct calls across the first two stages. The answer key could tell me whether the acceleration was right. It couldn’t tell me which model had helped calculate it.

I discarded those stages and added a check on every call after disabling the advisor. All 324 held-out calls reported only the intended model. The repository includes the audit records and a Python command to recount them without a model account.
