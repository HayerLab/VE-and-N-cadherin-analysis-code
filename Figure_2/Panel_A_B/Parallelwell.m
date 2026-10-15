
rows=2:7;
cols=2:11;  %[3 7]
sites=1;%:2%:8 %1:9
% %%
%% shot={1}; 
%% i=0;
%% for rows=2:2
%%     for cols=2:11
%%         i=i+1
%%         shot{i}=[num2str(rows),' ',num2str(cols),' 1;'];
%%         shot=shot';
%%     end 
%% end
%%
manualwells = [
2 2 1;
2 3 1;
2 4 1;
2 5 1;
2 6 1;
2 7 1;
2 8 1;
2 9 1;
2 10 1;
2 11 1;
3 2 1;
3 3 1;
3 4 1;
3 5 1;
3 6 1;
3 7 1;
3 8 1;
3 9 1;
3 10 1;
3 11 1;
4 2 1;
4 3 1;
4 4 1;
4 5 1;
4 6 1;
5 2 1;
5 3 1;
5 4 1;
5 5 1;
5 6 1;
6 2 1;
6 3 1;
6 4 1;
6 5 1;
6 6 1;
7 2 1;
7 3 1;
7 4 1;
7 5 1;
7 6 1;
];



manualcontrol=0;
numrows=length(rows);
numcols=length(cols);
numsites=length(sites);
shots=numrows*numcols*numsites;


if manualcontrol==1
    shots=size(manualwells,1);
end
time1=tic;
parfor shot=1:shots
    if manualcontrol==1
        row=manualwells(shot,1);
        col=manualwells(shot,2);
        site=manualwells(shot,3);
    else
        siteidx=mod(shot,numsites);
        if siteidx==0
            siteidx=numsites;
        end
        site=sites(siteidx);
        colidx=mod(ceil(shot/numsites),numcols);
        if colidx==0
            colidx=numcols;
        end
        col=cols(colidx);
        rowidx=ceil(shot/(numcols*numsites));
        row=rows(rowidx);
    end
    fprintf([num2str(row),'_',num2str(col),'_',num2str(site),'\n']);
    
    %%% Format Images %%%%%%%%%%%%%%%%%%%%%%%%%%%%
    %FormatFiles(row,col,site);
    
    %%% Timelapse %%%%%%%%%%%%%%%%%%%%%%%%%
    Timelapse4x(row,col,site);
    
    %%% Immunostain %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    %Immunostain_1_CalcBleedthroughRate(row,col,site);
    %Immunostain(row,col,site);
    %Immunostain_2_AddToTimelapse(row,col,site);
end
toc(time1)