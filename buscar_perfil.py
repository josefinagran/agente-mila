import glob
import os
p = os.path.expanduser('~') + r'\AppData\Roaming\Mozilla\Firefox\Profiles'
perfiles = glob.glob(p + r'\*')
for x in perfiles:
    print(x)