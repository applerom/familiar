# START_MODULE_CONTRACT: MOD-DESK-ISSUE
# PURPOSE: Give the local desk, terminal and hosted Access form one readable password generator.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - each issue uses independent random choices and no personal data [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-ACCOUNTS (compose the same function into the hosted desk)
# - MOD-DESK-ACCESS (owner handoff)
# :END_MODULE_CONTRACT
import secrets

PASSWORD_WORDS = """
arch atom area bake bark barn bass bean
bear bell belt bird blue boat body bolt
bone book bowl bulb bush cafe cake cane
card carp cart cave clay clip coal coat
coin cone cook corn crab crow cube curl
dawn deer desk dime dirt dish dock dove
draw drum duck dune dust echo edge fern
fire fish flag frog fuel gate gear gift
glow goat gold golf gown grit grip hare
harp hawk haze herb hill hive hoof horn
hose kite kiwi knob lace lake lamb lamp
land lawn leaf leek left lens lime line
link lion loaf lock loft loom loop rose
malt mare mast maze meal mesh milk mint
mist mole moon moss moth mule navy nest
node nose rain opal open oven palm pear
""".split()


def access_password():
    """Two groups a relative can read back by phone, with no case or symbol key."""
    return ''.join(f'{secrets.choice(PASSWORD_WORDS)}{secrets.randbelow(10_000):04d}' for _ in range(2))
