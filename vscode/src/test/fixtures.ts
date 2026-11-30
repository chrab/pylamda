/** Shared test data. */

/** A small valid file: 3 levels, 2 lines, 2 partners (temperatures and a row on two lines). */
export const VALID = `!MOLECULE
CO
!MOLECULAR WEIGHT
28.0
!NUMBER OF ENERGY LEVELS
3
!LEVEL + ENERGIES(cm^-1) + WEIGHT + J
    1     0.000000000     1.0     0
    2     3.845033413     3.0     1
    3    11.534919938     5.0     2
!NUMBER OF RADIATIVE TRANSITIONS
2
!TRANS + UP + LOW + EINSTEINA(s^-1) + FREQ(GHz) + E_u(K)
    1     2     1  7.203e-08     115.2712018     5.53
    2     3     2  6.910e-07     230.5380000    16.60
!NUMBER OF COLL PARTNERS
2
!COLLISIONS BETWEEN
2 CO-pH2 from Yang et al. (2010)
!NUMBER OF COLL TRANS
3
!NUMBER OF COLL TEMPS
3
!COLL TEMPS
   10.0   20.0   30.0
!TRANS+ UP+ LOW+ COLLRATES(cm^3 s^-1)
    1     2     1  3.3E-11  3.4E-11  3.5E-11
    2     3     1  2.9E-11  3.0E-11  3.1E-11
    3     3     2  7.0E-11  7.1E-11  7.2E-11
!COLLISIONS BETWEEN
6 CO + He -- Ref: 2002ApJ...571.1015C
!NUMBER OF COLL TRANS
2
!NUMBER OF COLL TEMPS
4
!COLL TEMPS
   10.0   20.0
   30.0   40.0
!TRANS+ UP+ LOW+ COLLRATES(cm^3 s^-1)
    1     2     1  3.3E-11  3.4E-11
                   3.5E-11  3.6E-11
    2     3     1  2.9D-11  3.0D-11  3.1D-11  3.2D-11

! Reference: some paper
! pylamda 0.1.0 fix: C02 collision block 1: ID 1 -> 2
`;

/** Lines of a text, as the extension passes them. */
export function lines(text: string): string[] {
  return text.split(/\r?\n/);
}
