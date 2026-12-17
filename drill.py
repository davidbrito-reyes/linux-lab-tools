#!/usr/bin/env python3
"""Synthetic recovery drill. No real data, passwords or saved keys."""
import hashlib, sys, tempfile
from pathlib import Path

def main():
    if len(sys.argv)!=1: raise SystemExit('No arguments. Synthetic data only.')
    try:
        from cryptography.fernet import Fernet, InvalidToken
    except ImportError:
        raise SystemExit('Drill unavailable. Requires Debian package python3-cryptography.')
    with tempfile.TemporaryDirectory(prefix='nexo-drill-') as tmp:
        home=Path(tmp)
        original=home/'fictional.csv'
        recovered=home/'restored.csv'
        encrypted=home/'fictional.csv.enc'
        original.write_bytes(b'id,company,status\n1,Fictional Lab Sample,trial\n')
        expected=hashlib.sha256(original.read_bytes()).hexdigest()
        ephemeral=Fernet(Fernet.generate_key())
        encrypted.write_bytes(ephemeral.encrypt(original.read_bytes()))
        original.unlink()
        try:
            ephemeral.decrypt(encrypted.read_bytes()[:-12])
        except InvalidToken:
            print('PASS: truncated copy rejected.')
        else:
            raise SystemExit('FAIL: truncated copy was accepted.')
        recovered.write_bytes(ephemeral.decrypt(encrypted.read_bytes()))
        if hashlib.sha256(recovered.read_bytes()).hexdigest()!=expected:
            raise SystemExit('FAIL: hash mismatch')
        print('PASS: synthetic CSV encrypted, restored and compared using SHA-256.')
        print('Disposable drill only. No durable backup or application restore was performed.')
if __name__=='__main__': main()
