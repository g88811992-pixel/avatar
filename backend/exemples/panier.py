import math


def total_panier(prix, remises=[]):
    total = 0
    for p in prix:
        total += p
    return totl


def est_vide(panier):
    if panier == None:
        return True
    return len(panier) == 0
