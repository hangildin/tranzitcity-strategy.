#!/usr/bin/env python3
"""Encrypt a management snapshot using only the deployment's public key.

Usage: python publish_snapshot.py --input PRIVATE.json --keyring keyring.json --output snapshot.json
Never commit PRIVATE.json or access codes. Requires cryptography. No secret is needed for encryption.
"""
import argparse, base64, gzip, hashlib, json, os, sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def encode(b: bytes) -> str:
    return base64.b64encode(b).decode('ascii')

def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get('schemaVersion') != 1:
        raise ValueError('Unsupported snapshot schema')
    for key in ('projects','tasks','initiatives','results','decisions','focus','roadmap'):
        if not isinstance(data.get(key), list):
            raise ValueError('Missing array: '+key)
    expected_tasks = {'MKT-'+str(i).zfill(3) for i in range(1,10)}
    expected_initiatives = {f'{p}-{i:02}' for p,n in [('S',9),('M',7),('L',6)] for i in range(1,n+1)}
    for key, ids in [('tasks',expected_tasks),('initiatives',expected_initiatives)]:
        rows = data[key]
        if len(rows) != len(ids) or {r.get('id') for r in rows} != ids:
            raise ValueError('IDs mismatch: '+key)
    if not isinstance(data.get('budget'),dict) or not data.get('asOf'):
        raise ValueError('Missing budget or date')

def seal(data: dict, ring: dict) -> dict:
    validate(data)
    if ring.get('format') != 'tc-keyring-v1':
        raise ValueError('Invalid keyring')
    pubbytes = base64.b64decode(ring['publicKey'], validate=True)
    if hashlib.sha256(pubbytes).hexdigest()[:32] != ring['keyId']:
        raise ValueError('Public key fingerprint mismatch')
    public = serialization.load_der_public_key(pubbytes)
    if not isinstance(public, rsa.RSAPublicKey) or public.key_size < 3072:
        raise ValueError('Invalid public key')
    plain = json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    if len(plain)>1000000:
        raise ValueError('Snapshot too large')
    compressed = gzip.compress(plain,mtime=0)
    key, iv = os.urandom(32), os.urandom(12)
    aad = ('tc-management/data/v1:'+ring['keyId']).encode('ascii')
    ciphertext = AESGCM(key).encrypt(iv,compressed,aad)
    wrapped = public.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    return {'format':'tc-envelope-v1','keyId':ring['keyId'],'encoding':'gzip-json','wrappedKey':encode(wrapped),'iv':encode(iv),'ciphertext':encode(ciphertext)}

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    parser.add_argument('--keyring',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    a=parser.parse_args()
    if a.input.resolve()==a.output.resolve() or a.keyring.resolve()==a.output.resolve():
        raise ValueError('Output must not overwrite input/keyring')
    result=seal(json.loads(a.input.read_text('utf-8')),json.loads(a.keyring.read_text('utf-8')))
    out=json.dumps(result,separators=(',',':')).encode('ascii')
    tmp=a.output.with_suffix('.tmp')
    tmp.write_bytes(out);tmp.replace(a.output)
    print('Encrypted snapshot:',a.output.name,'bytes:',len(out),'sha256:',hashlib.sha256(out).hexdigest())

if __name__=='__main__':
    try: main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print('Encryption failed:',exc,file=sys.stderr);sys.exit(1)
