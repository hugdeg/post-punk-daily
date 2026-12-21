"""Read-only Meta account preflight. Default: local configuration shape only.
Never calls mutation endpoints, reads the ledger, or prints tokens/account IDs.
"""
import argparse
import re
from publish import ADAPTERS, NETWORKS, graph, meta_id, required, Outcome

def accounts():
    channels=set(required("PPD_SOCIAL_NETWORKS").split(","))
    if not channels or channels-NETWORKS:
        raise ValueError("Invalid network selection")
    selected=channels & ADAPTERS.keys()
    if selected and not re.fullmatch(r"v\d{1,2}\.\d",required("PPD_META_VERSION")):
        raise ValueError("Invalid Graph version")
    out={}
    for network,prefix,suffix in (("facebook","PPD_FB","PAGE_ID"),("instagram","PPD_IG","USER_ID")):
        if network in selected:
            out[network]=(meta_id(prefix+"_"+suffix),required(prefix+"_TOKEN"))
    return out

def preflight(probe=False, query=graph):
    configs=accounts()
    result={}
    for network,(account,token) in configs.items():
        if not probe:
            result[network]="configured_not_tested"
            continue
        try:
            # GET only. Fixed numeric account IDs and fields, no URL or POST from config.
            data=query(account+"?fields=id",token)
            result[network]="identity_verified_permissions_unverified" if str(data.get("id",""))==account else "identity_mismatch"
        except (Outcome,ValueError,TypeError,AttributeError):
            result[network]="connection_unverified"
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--probe",action="store_true",help="Explicit read-only GET to selected Meta accounts")
    args=parser.parse_args()
    try: result=preflight(args.probe)
    except ValueError:
        print("Preflight blocked: configuration incomplete or invalid; no requests sent.")
        return 2
    for network,state in sorted(result.items()): print(network,state)
    if not result: print("No Meta network selected; no network calls.")
    print("No publication attempted. Identity does not establish publication scopes.")
    return 1 if any(x in ("identity_mismatch","connection_unverified") for x in result.values()) else 0
if __name__=="__main__":
    raise SystemExit(main())
