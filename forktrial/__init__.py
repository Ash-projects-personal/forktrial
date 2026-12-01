"""ForkTrial: evidence-first fork judging for coding agents.

A multi-agent orchestrator: a planner splits a real GitHub issue into distinct
fix strategies, parallel fork workers each write a patch for one strategy, a
probe runner executes the project's own tests against every fork in an
isolated git worktree, and a deterministic evidence judge picks the winner —
or abstains when no fork earns it. The judge never reads patch text.
"""

__version__ = "0.1.0"
