%% Name Plate_local_coordination_date_angle.m
% This script measures the local coordination of neighboring migrating
% cells by calculating a velocity correlation function
% corr(r)=dot(u,v)/(norm(u)*norm(v)), which is the cos(theta), where theta
% is the angle between velocity vectors of neighboring cells. 
% 160715 Arnold Hayer
% 200311 - extended to compute local density (number of cells in
% neighborhood), fixed bug resulting in false NaN returns of averaged
% corodination measurement

% Input: 
%     row_col_site_tracedata.mat - output of cell tracking code. 
%     row_col_site_tracedata.mat is a 3d-array with the first dimension being cells, the
%     second time-points.
%     Third dimension:
%     (:,:,1)   x-coordinates
%     (:,:,2)   y-coordinates
%          
% Output: 
%     The input datastructure tracedata.mat, but extended by additional layers in the 3rd dimension for
%     motility parameters, for each cell, and each timepoint: 
%     tracedata(:,:,9)  - angle of movement
%     tracedata(:,:,10) - single cell velocity
%     tracedata(:,:,11) - coordination with neighboring cells in the front, located within a 60µm sector ahead
%     tracedata(:,:,12) - coordination with lateral neighbors, located within lateral 120µm sectors)
%     tracedata(:,:,13) - coordination with neighboring cells in the back, located within a 60µm sector behind
%     tracedata(:,:,14) - coordination with all neighboring cells
%     tracedata(:,:,15) - persistence. col 1: net distance. Col2: total distance. Col3: net/total distance.
%     tracedata(:,:,16) - local cell density: Number of cell neighbors within coff 
% 
% Uses non built-in functions: 
%     angdiff.m
% 

%% init
clear; close all
clc;

root='D:\2024.11.5_Cell tracking_WT_C5C2_OE_KO\Raw\Results';
datadir=[root,filesep,'coordination_analysis_200619_64'];
if ~exist (datadir)
    mkdir(datadir);
end
%% params
% coff for 4x no binning
% 25 pixels =40.5 µm radius
% 70 pixels = 113 µm
% 100 pixels = 162 µm
% 63 pixels=100 µm
% 32 pixels=50 µm
% for 10x : 100 µm = 154 pixels
coff=64; % distance cutoff for coordination measurement
tstep=1; % time step (set to greater than 1 if interval for which coordination is computed should be longer than image capture interval)
SF=1; % startframe
EF=48; % endframe
displ_coff=[];numcell=[];numcellcoor=[];

%% looping through different wells
vcell=[];
% loop through wells
for rows=2:7
    for cols=2:6
        load([root filesep 'tracedata_' num2str(rows) '_' num2str(cols) '_1.mat']);
        tracedata(:,:,9:14)=NaN(size(tracedata,1),size(tracedata,2),6); % Preallocate space for information added
        % loop through frames
        for frame=SF:tstep:(EF-tstep)
            tm1=[tracedata(:,frame,1) tracedata(:,frame,2)]; % x-y coordinates at time point 1
            tm4=[tracedata(:,frame+tstep,1) tracedata(:,frame+tstep,2)]; % x-y coordinates at time point 1+tstep
            len=length(tm1);
            
            % velocity and angle vectors (atot - vector angle, vtot - vector length); 
            d=tm4-tm1; % Vectors connecting two successive points. 
            [atot vtot]=cart2pol(d(:,1),d(:,2)); 
            tracedata(:,frame,9)=atot;
            tracedata(:,frame,10)=vtot;
            % pairwise distances
            % The distances are arranged in the order (2,1), (3,1), ...,
            % (n,1), (3,2), ..., (n,2), ..., (n,n?1))
            dtot=pdist(tm1);
            dtot=squareform(dtot);
            coordination=[];
           
            %looping through objects
            coor_obj=NaN(length(tracedata),1);
            neighbors=NaN(length(tracedata),1);
            for n=1:length(tracedata)
                %objects within distance (coff)
                if ~isempty(dtot)
                    dff=dtot(n,:); % vector with distances between object n and all other objects
                    dff=find(dff<coff & dff>0); % Selects cells within a ring with radius coff
                else
                    dff=[];
                end
                
                % Record the number of objects within neighborhood coff 
                if ~isempty(dff)
                    tracedata(n,frame,16)=size(dff,2);
                else
                    tracedata(n,frame,16)=0;
                end
                
                % Calculate coordinaton for all neighbors
                if ~isempty(dff) %selects distances unequal zero
                    %object vectors
                    aval=atot(n); % angle of object n
                    %Determine angle difference between object n and its
                    angles=atot(dff,:); % angles of neighbors
                    angles_diff=angdiff(angles,ones(size(dff')).*aval); % angular difference between query vector and its neighbors
                    coor_all=cos(angles_diff); % equivalent to dot(u,v)/(norm(u)*norm(v))
                
                    tracedata(n,frame,14)=nanmean(coor_all);
                    % identify front, back, lateral neighbors
                    % x-y coordinates of all neighbors
                    LocNeighbors=[tracedata(dff,frame,1),tracedata(dff,frame,2)]; 
                    % scatter(tracedata(dff,frame,1),tracedata(dff,frame,2)); hold on;               
                    % Generate vectors connecting cell being analyzed with its neighbors
                    Connecting=LocNeighbors-repmat([tracedata(n,frame,1),tracedata(n,frame,2)],length(dff),1);
                    %scatter(tracedata(n,frame,1),tracedata(n,frame,2),'r');
                    %plot([tracedata(n,frame,1) tracedata(n,frame+1,1)],[tracedata(n,frame,2),tracedata(n,frame+1,2)]);
                    [ConnectingAng,~]=cart2pol(Connecting(:,1),Connecting(:,2)); % angle of vectors connecting location of cell n and its neighbors               
                    % Absolute angular difference between movement of cell n and location of the neigbors in radians
                    angles_diffLoc=abs(angdiff(ConnectingAng,ones(size(dff')).*aval));

                    % Select cells satisfying "front" criterion (angdiff equal or smaller than 30µm)
                    frontcells=find(angles_diffLoc<=(pi/6));
                    %scatter(tracedata(dff(frontcells),frame,1),tracedata(dff(frontcells),frame,2),'g');
                    if ~isempty(frontcells) %
                        tracedata(n,frame,11)=nanmean(coor_all(frontcells)); % equivalent to dot(u,v)/(norm(u)*norm(v))
                    else
                        tracedata(n,frame,11)=NaN;
                    end
                    % Select cells satisfying "lateral" criterion (angdiff greater than 30µm and smaller than 150µm)
                    sidecells=find(angles_diffLoc>pi/6 & angles_diffLoc<(5*pi/6));
                    %scatter(tracedata(dff(sidecells),frame,1),tracedata(dff(sidecells),frame,2),'y');
                    if ~isempty(sidecells) %
                        tracedata(n,frame,12)=nanmean(coor_all(sidecells)); % equivalent to dot(u,v)/(norm(u)*norm(v))
                    else
                        tracedata(n,frame,12)=NaN;
                    end

                    % Select cells satisfying "rear" criterion (angdiff equal or grater than 150µm and equal or smaller than 180µm)
                    backcells=find(angles_diffLoc>=(5*pi/6));
                    %scatter(tracedata(dff(backcells),frame,1),tracedata(dff(backcells),frame,2),'b');axis equal;
                    if ~isempty(backcells) %
                        tracedata(n,frame,13)=nanmean(coor_all(backcells)); % equivalent to dot(u,v)/(norm(u)*norm(v))
                    else
                        tracedata(n,frame,13)=NaN;
                    end
                           
                else
                    tracedata(n,frame,11)=NaN;
                    tracedata(n,frame,12)=NaN;
                    tracedata(n,frame,13)=NaN;
                end
           end %objects
           disp([num2str(coff),'  ',num2str(rows),'  ', num2str(cols),'  ', num2str(frame)]);
           
       end %frame  
       % compute persistence
       % Net distance traveled between SF and EF
        LocStart=[tracedata(:,SF,1) tracedata(:,SF,2)]; % x-y coordinates at time point SF
        LocEnd=[tracedata(:,EF,1) tracedata(:,EF,2)]; % x-y coordinates at time point EF
        StartEnd=LocEnd-LocStart;
        [TotAng TotDist]=cart2pol(StartEnd(:,1),StartEnd(:,2));
        tracedata(:,1,15)=TotDist;

        % Sum of displacement per frame:
        velocity=tracedata(:,:,10);
        tracedata(:,2,15)=sum(velocity(:,SF:(EF-1)),2);

        % Persistence = Net distance / total distance
        tracedata(:,3,15)=tracedata(:,1,15)./tracedata(:,2,15);
       
       
       
       
       save([datadir,filesep,num2str(rows),'_',num2str(cols),'_1_coordination_analysis100µm_',num2str(SF),'-',num2str(EF),'.mat'],'tracedata');
   end % cols
end % rows 

disp('done!');
