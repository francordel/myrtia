"""Shields that plug into the defence pipeline from their own module.

Every module in this package is imported on first use of the shield catalogue and calls
`myrtia.defenses.register_defense`, so adding a shield never edits the core."""
