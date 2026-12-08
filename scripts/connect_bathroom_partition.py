"""V23: promote the W17/W23 analysis slit to a user-confirmed solid bridge."""
from build_white_model import export, ROOT

if __name__=='__main__':
    export(out=ROOT/'output/v23-connected-partition',connect_partition=True)
