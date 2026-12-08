// Gate minimo Gmsh -> OpenFOAM: cubo 2 x 2 x 2 m com seis grupos fisicos.
// MSH2 e escolhido para a leitura comprovavel pelo gmshToFoam do OpenFOAM.
SetFactory("OpenCASCADE");
Box(1) = {0, 0, 0, 2, 2, 2};

Physical Surface("salome_solo") = {5};
Physical Surface("salome_topo") = {6};
Physical Surface("salome_entrada") = {1};
Physical Surface("salome_saida") = {2};
Physical Surface("salome_lateral_oeste") = {3};
Physical Surface("salome_lateral_leste") = {4};
Physical Volume("salome_ar") = {1};

Mesh.MeshSizeMin = 0.5;
Mesh.MeshSizeMax = 0.5;
