"""LOCKS + NEIGHBOR LINK and upstream KITS on all stock effects."""
from remix.schema import Remix
from remix import stock
REMIX=Remix(name='locks-neighbor-link',image_name='LOCKS LINK',family='mods',
doc='LOCKS playable audio parameter snapshots and NEIGHBOR LINK, with KITS and all stock effects.',
modules=('STORE','KITS','BATCH_BUGFIXES','LOCKS','NEIGHBOR LINK',*stock.EFFECTS),fallback='NONE')
