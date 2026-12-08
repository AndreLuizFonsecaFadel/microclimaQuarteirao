// Gate minimo de celulas nao tetraedricas: cubo hexaedrico 2 x 2 x 2 m.
// Mantem os mesmos grupos fisicos semanticos do gate tetraedrico.
SetFactory("OpenCASCADE");
Box(1) = {0, 0, 0, 2, 2, 2};

Physical Surface("salome_solo") = {5};
Physical Surface("salome_topo") = {6};
Physical Surface("salome_entrada") = {1};
Physical Surface("salome_saida") = {2};
Physical Surface("salome_lateral_oeste") = {3};
Physical Surface("salome_lateral_leste") = {4};
Physical Volume("salome_ar") = {1};

Transfinite Curve {1:12} = 5;
Transfinite Surface {1:6};
Recombine Surface {1:6};
Transfinite Volume {1};
Recombine Volume {1};
